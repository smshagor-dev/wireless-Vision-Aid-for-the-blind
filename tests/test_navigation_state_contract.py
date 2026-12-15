from core.navigation_state_contract import navigation_state
from research.check_navigation_contract import check


def test_exhaustive_snapshot_model():
    result = check()
    assert result["valuations"] == 256
    assert result["one_step_pairs"] == 65536
    assert result["violations"] == 0


def test_explicit_metric_gate_even_when_cevg_permits():
    state, _ = navigation_state(
        frame_present=True, pose_present=True, path_present=True,
        metric_map=False, metric_pose=True, fresh_pose=True,
        cevg_enabled=True, cevg_permits=True,
    )
    assert state == "DEGRADED"
