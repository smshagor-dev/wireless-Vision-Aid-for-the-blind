"""Pure snapshot contract for the navigation state publication boundary.

This is a software policy, not a physical path-safety certificate.
"""


def navigation_state(*, frame_present: bool, pose_present: bool,
                     path_present: bool, metric_map: bool, metric_pose: bool,
                     fresh_pose: bool, cevg_enabled: bool,
                     cevg_permits: bool) -> tuple[str, str]:
    if not frame_present:
        return "STOP", "camera_frame_missing"
    if not pose_present:
        return "STOP", "localization_unavailable"
    if not path_present:
        return "STOP", "path_not_found"
    if not (metric_map and metric_pose and fresh_pose):
        return "DEGRADED", "uncalibrated_or_stale_geometry"
    if cevg_enabled and not cevg_permits:
        return "DEGRADED", "cevg_abstention"
    return "GUIDANCE_AVAILABLE", "path_available"
