from dataclasses import replace
from research.heldout_warning_ablation import Scene, generate, decision, evaluate, tune


def scene():
    return Scene(True,.8,True,True,True,.2,.1,.02,.04)


def test_component_ablation():
    s=scene()
    assert decision(s,"capture_bound",.5,.5)
    assert not decision(replace(s,authentic=False),"capture_bound",.5,.5)
    assert decision(replace(s,authentic=False),"without_provenance",.5,.5)
    assert not decision(replace(s,clock_valid=False),"capture_bound",.5,.5)
    assert decision(replace(s,clock_valid=False),"without_clock_gate",.5,.5)
    assert not decision(replace(s,true_age=.7),"capture_bound",.5,.5)
    assert decision(replace(s,true_age=.7),"without_age_gate",.5,.5)


def test_tuning_and_denominators():
    scenes=generate(12,100,"mixed")
    age,score=tune(scenes,"receiver_age")
    r=evaluate(scenes,"receiver_age",age,score)
    assert r["tp"]+r["fp"]+r["tn"]+r["fn"]==100
    assert r["unauthenticated_issued"]==0
    assert scenes==generate(12,100,"mixed")
