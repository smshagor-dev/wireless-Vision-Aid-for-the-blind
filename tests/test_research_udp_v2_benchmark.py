from research.benchmark_secure_udp_v2 import run_case, summarize


def test_paired_loopback_smoke():
    plain = run_case("plain_control", 8192, 0, 0, 3, 42)
    secure = run_case("aes_gcm_v2", 8192, 0, 0, 3, 42)
    assert all(r["complete"] and r["socket_errors"] == 0 for r in plain + secure)
    assert all(b["sent_bytes"] - a["sent_bytes"] == 28*a["chunks"] for a,b in zip(plain,secure))
    assert all(r["p95_complete_ms"] is not None for r in summarize(plain + secure))


def test_total_loss_not_reported_as_success_latency():
    rows = run_case("aes_gcm_v2", 8192, 1, 0, 2, 42)
    assert all(not r["complete"] for r in rows)
    summary = summarize(rows)[0]
    assert summary["completion_rate"] == 0
    assert summary["p99_complete_ms"] is None
