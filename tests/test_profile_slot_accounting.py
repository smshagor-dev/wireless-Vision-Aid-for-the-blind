import sys
import pytest
from research.profile_sustained_receiver import run_case


@pytest.mark.skipif(sys.platform!="linux",reason="Linux procfs profiling")
@pytest.mark.parametrize("rate",[3,7,30])
def test_exact_slot_count(rate):
    rows=run_case("legacy",rate,1,0)
    assert rows[0]["scheduled_slots"]==rate
    assert rows[0]["completed"]+rows[0]["missed_slots"]==rate
