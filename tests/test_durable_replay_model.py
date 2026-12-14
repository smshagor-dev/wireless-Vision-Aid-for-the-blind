from research.check_durable_replay_model import check


def test_reachable_state_model():
    result=check()
    assert result["states"]>1 and result["transitions"]>0
    assert result["violations"]==0
