import json
import os
import signal
import threading
import time

import cv2

from offline_utils import configure_offline_env, ensure_local_model

OFFLINE_MODE = configure_offline_env()
from ultralytics import YOLO

from core.config import load_config, validate_navigation_config
from core.logger import setup_json_logger
from core.safety import SafetyStatePublisher
from core.navigation_state_contract import navigation_state
from core.evidence_gate import GateConfig
from core.navigation_cevg_adapter import evaluate_local_navigation
from core.decision_recorder import write_decision
from mapping.occupancy_grid import OccupancyGrid
from mapping.orbslam3_bridge import ORBSLAM3Bridge
from mapping.slam import VisualOdometry
from metrics import Metrics
from navigation.planner import PathPlanner
from perception.depth_estimator import DepthEstimator
from perception.perception_mapping import update_grid_from_frame


def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return bool(default)
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _extract_detections(results, conf_thres=0.5):
    detections = []
    for result in results:
        for box in result.boxes:
            confidence = float(box.conf[0])
            if confidence < conf_thres:
                continue
            class_id = int(box.cls[0])
            detections.append(
                {
                    "class_name": result.names[class_id],
                    "bbox": box.xyxy[0].cpu().numpy(),
                    "confidence": confidence,
                }
            )
    return detections


def _load_goal_from_file(path, last_goal):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        goal = data.get("goal", {})
        return {
            "x": float(goal.get("x")),
            "y": float(goal.get("y")),
            "frame": data.get("frame", "local"),
        }
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return last_goal


def _get_goal(cfg, last_goal):
    nav_cfg = cfg["navigation"]
    if nav_cfg.get("goal_source", "file") == "file":
        return _load_goal_from_file(nav_cfg.get("goal_file", "config/goal.json"), last_goal)
    return last_goal


def _goal_world(pose, goal, fallback_relative):
    if goal is None:
        return pose[0] + fallback_relative[0], pose[1] + fallback_relative[1]
    if goal.get("frame") == "world":
        return goal["x"], goal["y"]
    return pose[0] + goal["x"], pose[1] + goal["y"]


def main():
    cfg = validate_navigation_config(load_config("config/config.yaml"))
    os.makedirs(cfg["system"]["log_dir"], exist_ok=True)
    logger = setup_json_logger(
        "navigation_pipeline",
        os.path.join(cfg["system"]["log_dir"], "system.log"),
        cfg["system"]["log_level"],
    )
    safety = SafetyStatePublisher(cfg["navigation"]["safety_state_file"])
    safety.stop("initializing")

    stop_event = threading.Event()

    def handle_signal(signum, _frame):
        logger.info("Signal %s received; stopping navigation pipeline", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, handle_signal)
    try:
        signal.signal(signal.SIGTERM, handle_signal)
    except (AttributeError, ValueError):
        pass

    headless = _env_bool("WVAB_NAV_HEADLESS", cfg["system"].get("headless", False))
    metrics_enabled = _env_bool("WVAB_METRICS_ENABLED", cfg["system"].get("metrics_enabled", True))
    metrics_port = int(os.environ.get("WVAB_METRICS_PORT", cfg["system"].get("metrics_port", 8000)))

    cam_cfg = cfg["camera"]
    cap = cv2.VideoCapture(cam_cfg["source"])
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam_cfg["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg["height"])
    cap.set(cv2.CAP_PROP_FPS, cam_cfg["fps"])
    if not cap.isOpened():
        safety.stop("camera_open_failed")
        raise RuntimeError("Camera could not be opened")

    model_path = ensure_local_model(cfg["perception"]["yolo_model"], offline=OFFLINE_MODE)
    model = YOLO(model_path)
    depth_cfg = cfg["perception"]["depth"]
    depth = DepthEstimator(model_name=depth_cfg["backend"], device="auto", logger=logger)

    intr = cam_cfg["intrinsics"]
    metric_depth_ready = bool(depth_cfg.get("metric_calibrated", False)) and bool(intr.get("calibrated", False))
    metric_depth_scale = float(depth_cfg["scale_m"]) if metric_depth_ready else None
    if not metric_depth_ready:
        logger.warning(
            "Metric depth mapping disabled: camera/depth scale is not calibrated. "
            "Guidance will remain DEGRADED unless another calibrated map source is available."
        )

    grid_cfg = cfg["mapping"]["occupancy_grid"]
    grid = OccupancyGrid(
        width_m=grid_cfg["width_m"],
        height_m=grid_cfg["height_m"],
        resolution=grid_cfg["resolution"],
        origin=(grid_cfg["origin_x"], grid_cfg["origin_y"]),
    )

    vo = VisualOdometry(intr["fx"], intr["fy"], intr["cx"], intr["cy"])
    slam_cfg = cfg["mapping"].get("slam", {})
    orbslam_metric = bool(slam_cfg.get("metric_scale_calibrated", False))
    orbslam = None
    if slam_cfg.get("backend", "vo") == "orbslam3":
        orbslam = ORBSLAM3Bridge(
            command=slam_cfg.get("command", []),
            pose_file=slam_cfg.get("pose_file"),
            map_points_file=slam_cfg.get("map_points_file"),
            logger=logger,
        )
        try:
            orbslam.start()
        except Exception as exc:
            logger.warning("ORB-SLAM3 start failed; falling back to VO: %s", exc)
            orbslam = None

    planner = PathPlanner(
        allow_diagonal=cfg["planning"]["allow_diagonal"],
        smooth=cfg["planning"]["smooth_path"],
    )
    metrics = None
    if metrics_enabled:
        try:
            metrics = Metrics(port=metrics_port)
            metrics.start()
            logger.info("Prometheus metrics listening on port %s", metrics_port)
        except Exception as exc:
            metrics = None
            logger.warning("Metrics server unavailable; continuing without Prometheus: %s", exc)

    frames = 0
    last_fps_ts = time.time()
    last_goal = None
    last_goal_check = 0.0
    last_frame_ok = time.time()
    last_metric_vo_scale = time.time()
    localization_stale_s = float(cfg["navigation"].get("localization_stale_s", 1.5))
    cevg_enabled = _env_bool("WVAB_RESEARCH_CEVG_ENABLED", False)
    cevg_config = GateConfig(
        max_age_s=float(os.environ.get("WVAB_RESEARCH_CEVG_MAX_AGE_S", "0.5")),
        min_confidence=float(os.environ.get("WVAB_RESEARCH_CEVG_MIN_CONFIDENCE", "0.5")),
    ) if cevg_enabled else None
    research_trace_path = os.environ.get("WVAB_RESEARCH_TRACE_PATH", "").strip()
    research_run_id = os.environ.get("WVAB_RESEARCH_RUN_ID", "local_experiment")
    if research_trace_path and (
        not research_run_id or not all(
            ch.isalnum() and ch.isascii() or ch in "_-" for ch in research_run_id
        )
    ):
        raise ValueError("WVAB_RESEARCH_RUN_ID must contain only ASCII letters, digits, '_' and '-'")
    frame_sequence = 0
    if cevg_enabled:
        logger.warning("Experimental CEVG enabled: local receiver-observation age only; not camera capture age")

    try:
        while not stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                if time.time() - last_frame_ok > 1.0:
                    safety.stop("camera_frame_missing")
                logger.warning("Camera frame missing")
                stop_event.wait(0.1)
                continue
            last_frame_ok = time.time()
            frame_read_monotonic = time.monotonic()
            frame_sequence += 1

            t0 = time.time()
            results = model(frame, verbose=False)
            detections = _extract_detections(results, cfg["perception"]["confidence"])
            depth_map = depth.predict(frame)
            metric_depth_map = None
            if metric_depth_ready and depth_map is not None:
                metric_depth_map = depth_map * metric_depth_scale

            pose = None
            pose_source = "none"
            localization_is_metric = False
            localization_fresh = True

            if orbslam is not None:
                pose = orbslam.read_pose()
                if pose is not None:
                    pose_source = "orbslam3"
                    localization_is_metric = orbslam_metric

            if pose is None:
                vo_input_depth = metric_depth_map if metric_depth_ready else depth_map
                pose, vo_scale = vo.update(
                    frame,
                    depth_map=vo_input_depth,
                    require_metric_depth=metric_depth_ready,
                )
                pose_source = "vo"
                localization_is_metric = metric_depth_ready
                if metric_depth_ready:
                    if vo_scale is not None:
                        last_metric_vo_scale = time.time()
                    localization_fresh = (time.time() - last_metric_vo_scale) <= localization_stale_s

            if pose is None:
                safety.stop("localization_unavailable")
                continue

            map_is_metric = False
            if metric_depth_map is not None and localization_is_metric and localization_fresh:
                update_grid_from_frame(
                    detections,
                    metric_depth_map,
                    grid,
                    intrinsics=intr,
                    depth_scale=1.0,
                    sensor_origin=(pose[0], pose[1]),
                )
                map_is_metric = True

            if (
                orbslam is not None
                and pose_source == "orbslam3"
                and localization_is_metric
                and slam_cfg.get("use_map_points", True)
            ):
                points = orbslam.read_map_points()
                if points:
                    grid.update_from_points(points, sensor_origin=(pose[0], pose[1]))
                    map_is_metric = True

            if metrics is not None:
                metrics.observe_inference(time.time() - t0)

            if time.time() - last_goal_check > 0.5:
                last_goal = _get_goal(cfg, last_goal)
                last_goal_check = time.time()
            goal_world = _goal_world(pose, last_goal, cfg["navigation"]["fallback_goal_relative"])
            start = grid.world_to_grid(pose[0], pose[1])
            goal = grid.world_to_grid(goal_world[0], goal_world[1])

            p0 = time.time()
            path = planner.plan(grid, start, goal)
            if metrics is not None:
                metrics.observe_planner(time.time() - p0)

            state_metadata = {
                "pose": [float(pose[0]), float(pose[1])],
                "localization_source": pose_source,
                "localization_metric": localization_is_metric,
                "localization_fresh": localization_fresh,
                "map_metric": map_is_metric,
            }
            if cevg_config is not None and path:
                cevg_decision = evaluate_local_navigation(
                    frame_read_monotonic=frame_read_monotonic,
                    decision_monotonic=time.monotonic(),
                    detections=detections,
                    camera_source=cam_cfg["source"],
                    localization_fresh=localization_fresh,
                    metric_calibrated=bool(map_is_metric and localization_is_metric),
                    path_available=True,
                    config=cevg_config,
                )
                state_metadata["cevg_reason"] = cevg_decision.reason
                state_metadata["cevg_age_s"] = cevg_decision.age_s
            state, reason = navigation_state(
                frame_present=True, pose_present=True, path_present=bool(path),
                metric_map=map_is_metric, metric_pose=localization_is_metric,
                fresh_pose=localization_fresh, cevg_enabled=cevg_config is not None,
                cevg_permits=bool(cevg_config is not None and path and cevg_decision.action == "GUIDE"),
            )
            if path:
                state_metadata["path_points"] = len(path)
            safety.publish(state, reason, **state_metadata)

            if research_trace_path:
                legacy_guidance = bool(path and map_is_metric and localization_is_metric and localization_fresh)
                proposed_action = (
                    "GUIDE" if state_metadata.get("cevg_reason") == "evidence_valid"
                    else "ABSTAIN" if cevg_enabled else "NOT_ENABLED"
                )
                research_row = {
                    "run_id": research_run_id,
                    "frame_number": frame_sequence,
                    "frame_age_s": round(max(0.0, time.monotonic() - frame_read_monotonic), 6),
                    "max_detection_confidence": max(
                        (float(d["confidence"]) for d in detections), default=0.0
                    ),
                    "localization_fresh": bool(localization_fresh),
                    "metric_calibrated": bool(map_is_metric and localization_is_metric),
                    "path_available": bool(path),
                    "existing_navigation_action": "GUIDE" if legacy_guidance else "ABSTAIN",
                    "cevg_action": proposed_action,
                    "cevg_reason": state_metadata.get("cevg_reason", "not_evaluated"),
                }
                try:
                    write_decision(research_trace_path, research_row)
                except OSError as exc:
                    logger.warning("Research trace recording unavailable: %s", type(exc).__name__)

            frames += 1
            if time.time() - last_fps_ts >= 1.0:
                if metrics is not None:
                    metrics.set_camera_fps(frames / (time.time() - last_fps_ts))
                    metrics.update_uptime()
                frames = 0
                last_fps_ts = time.time()

            if not headless:
                cv2.imshow("Navigation Pipeline", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    stop_event.set()
    finally:
        safety.stop("pipeline_stopped")
        if orbslam is not None:
            orbslam.stop()
        cap.release()
        if not headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
