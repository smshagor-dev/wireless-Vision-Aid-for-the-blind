import logging
from pathlib import Path
from unittest.mock import patch

import pytest

from core.durable_replay import DurableReplayStore
from core.udp_protocol import MAX_DATA_FRAME_ID
from research.benchmark_receiver_faults import receiver, auth, ADDR, SESSION


def test_restart_stale_refresh_and_completed_frame(tmp_path):
    p = tmp_path/"state.sqlite"
    s = DurableReplayStore(p)
    assert s.record_if_fresh(1,1,0)
    assert s.record_completed_frame(1,10)
    r = DurableReplayStore(p)
    assert not r.record_if_fresh(1,2,5)
    assert not r.record_if_fresh(1,2,11)
    assert r.record_if_fresh(1,3,11)
    assert not r.record_completed_frame(1,10)
    assert r.record_completed_frame(1,11)
    assert not s.record_completed_frame(1,11)


def test_capacity_no_eviction_and_exhaustion(tmp_path):
    p = tmp_path/"state.sqlite"
    s = DurableReplayStore(p,max_sessions=1)
    assert s.record_if_fresh(1,1,MAX_DATA_FRAME_ID)
    assert s.record_completed_frame(1,MAX_DATA_FRAME_ID)
    assert not s.record_completed_frame(1,0)
    assert not s.record_if_fresh(1,2,0)
    assert not s.record_if_fresh(2,1,0)
    assert not DurableReplayStore(p,max_sessions=1).record_if_fresh(1,1,0)
    with pytest.raises(RuntimeError):
        DurableReplayStore(p,max_sessions=2)


def test_real_receiver_commit_blocks_failed_storage(tmp_path):
    key = bytes(range(32))
    s = receiver(tmp_path/"legacy.json",key)
    s.replay_state = DurableReplayStore(tmp_path/"durable.sqlite")
    assert auth(s,key,next_frame=1)[0]
    with patch.object(s.replay_state,"record_completed_frame",side_effect=OSError("injected")):
        assert not s._commit_completed_frame({},ADDR,SESSION,1)
    assert s.last_completed_frame[(ADDR,SESSION)] == 0
    assert s._commit_completed_frame({},ADDR,SESSION,1)
    assert not s._commit_completed_frame({},ADDR,SESSION,1)
