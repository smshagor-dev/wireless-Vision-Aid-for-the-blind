"""Exhaustive finite Boolean snapshot model and implementation conformance.

Checks all input valuations and all one-step transitions between valuations.
No timing, sensor correctness, authentication, process crash or physical safety
is modeled. Recovery is conditional on valid evidence on the next evaluation.
"""
import argparse
import itertools
import json
from pathlib import Path

from core.navigation_state_contract import navigation_state

FIELDS = ("frame_present", "pose_present", "path_present", "metric_map",
          "metric_pose", "fresh_pose", "cevg_enabled", "cevg_permits")


def check():
    valuations = [dict(zip(FIELDS, bits)) for bits in itertools.product((False, True), repeat=len(FIELDS))]
    states = []
    counts = {}
    for inputs in valuations:
        state, reason = navigation_state(**inputs)
        hard = all(inputs[k] for k in FIELDS[:3])
        eligible = hard and all(inputs[k] for k in FIELDS[3:6]) and (
            not inputs["cevg_enabled"] or inputs["cevg_permits"])
        expected = "STOP" if not hard else "GUIDANCE_AVAILABLE" if eligible else "DEGRADED"
        if state != expected or not reason:
            raise AssertionError((inputs, expected, state, reason))
        states.append((eligible, state))
        counts[state] = counts.get(state, 0) + 1
    edges = 0
    for old_eligible, old_state in states:
        for new_eligible, new_state in states:
            # Immediate revocation and conditional one-evaluation recovery.
            if old_state == "GUIDANCE_AVAILABLE" and not new_eligible and new_state == "GUIDANCE_AVAILABLE":
                raise AssertionError("revocation violation")
            if new_eligible and new_state != "GUIDANCE_AVAILABLE":
                raise AssertionError("conditional recovery violation")
            edges += 1
    return {"model": "memoryless_boolean_snapshot", "valuations": len(states),
            "one_step_pairs": edges, "state_counts": counts, "violations": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = check()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
