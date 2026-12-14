import pytest
from research.analyze_measured_evidence import paired, compare


def test_paired_constant_difference():
    r=paired({0:1,1:5,2:9},{0:3,1:7,2:11})
    assert r["n_pairs"]==3
    assert r["delta"]==r["ci95_low"]==r["ci95_high"]==2


def test_missing_pairs_are_rejected():
    with pytest.raises(ValueError):
        paired({0:1,1:2},{0:1,2:2})


def test_missing_latency_is_not_zero():
    with pytest.raises(ValueError):
        compare([dict(mode="a",run=0,m="")],"a","b","m")
