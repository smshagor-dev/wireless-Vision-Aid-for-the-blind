import sys
import pytest
from research.profile_sustained_receiver import run_case


@pytest.mark.skipif(sys.platform!="linux",reason="Linux procfs profiling")
@pytest.mark.parametrize("mode",["legacy","durable"])
def test_profile_smoke(mode):
    rows=run_case(mode,5,1,0)
    assert len(rows)==1
    assert rows[0]["completed"]>0
    assert rows[0]["rss_kib"]>0
    assert rows[0]["cpu_s"]>=0
