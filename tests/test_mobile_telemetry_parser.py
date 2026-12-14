import json
import pytest
from research.parse_mobile_telemetry import parse


def event(**overrides):
    row=dict(schema=1,sequence=1,stage="tts_plugin_call",start_us=20,end_us=40,
             duration_us=20,success=True,rss_bytes=None)
    row.update(overrides)
    return "I/flutter: WVAB_RESEARCH "+json.dumps(row)


def test_valid_and_out_of_order():
    assert [r["sequence"] for r in parse([event(sequence=2),"other",event()])]==[1,2]


def test_reject_duplicate_and_inconsistent():
    with pytest.raises(ValueError):
        parse([event(),event()])
    with pytest.raises(ValueError):
        parse([event(duration_us=99)])
    with pytest.raises(ValueError):
        parse(["other"])
