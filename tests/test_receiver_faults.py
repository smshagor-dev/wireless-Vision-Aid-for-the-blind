import time
from collections import OrderedDict

import pytest

from core.udp_auth_state import ReplayStateStore
from core.udp_runtime import UDPVisionServer
from research.benchmark_receiver_faults import SCENARIOS, run_case


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_production_assembly_faults(scenario):
    rows = run_case(scenario, 0, 12, 42)
    assert all(r["completed"] == r["expected"] for r in rows)


def test_failed_retired_bind_preserves_live_replay_baseline():
    server = UDPVisionServer.__new__(UDPVisionServer)
    server.sessions, server.last_completed_frame = {}, {}
    server.retired_sessions = OrderedDict()
    addr = ("127.0.0.1", 9999)
    assert server._bind_session(addr, 1, 1.)
    assert server._bind_session(addr, 2, 2.)
    server.last_completed_frame[(addr,2)] = 50
    assert not server._bind_session(addr, 1, 3.)
    assert server.sessions[addr]["session_id"] == 2
    assert server.last_completed_frame[(addr,2)] == 50
    assert (addr,2) not in server.retired_sessions


def test_watchdog_even_without_accepted_packets():
    server = UDPVisionServer.__new__(UDPVisionServer)
    server.remote_cevg_enabled = False
    server.sessions = {}
    server.auth_ttl_s = 120.
    server.last_frame_mono = time.monotonic()-10
    server.watchdog_server_frame_idle_s = 1.
    buffers = {("addr",1,1): {"created":time.monotonic()-10}}
    with pytest.raises(RuntimeError, match="watchdog"):
        server._maintain_receiver(buffers,time.monotonic()-2)
    assert not buffers


def test_persistence_failure_rolls_back_memory(tmp_path, monkeypatch):
    store = ReplayStateStore(tmp_path/"state.json",max_sessions=1)
    assert store.record_if_fresh(1,1,1)
    def fail():
        raise OSError("injected write failure")
    monkeypatch.setattr(store,"_save",fail)
    with pytest.raises(OSError):
        store.record_if_fresh(2,1,1)
    assert list(store.sessions) == ["1"]
    assert store.sessions["1"]["auth_counter"] == 1
