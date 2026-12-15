"""Held-out synthetic warning comparisons; no physical scenes or device claims.

Select each baseline's thresholds on separate training seeds, then evaluate
on frozen test seeds. Synthetic truth is geometric, not an eligibility gate.
"""
import argparse
import csv
import hashlib
import json
import random
import statistics
import subprocess
from dataclasses import dataclass
from pathlib import Path

from core.evidence_gate import GateConfig
from core.remote_capture_proof import CaptureProof
from core.remote_guidance_release import release_remote_obstacle_warning
from research.independent_scene_simulation import bearing
from research.analyze_measured_evidence import paired

SCENARIOS=("nominal","mixed","burst")
BASELINES=("confidence","receiver_age","point_age","capture_bound","oracle_age")
ABLATIONS=("without_provenance","without_clock_gate","without_age_gate","without_score_gate")
AGES=(0.15,0.25,0.35,0.5,0.75,1.0,1.5)
SCORES=(0.3,0.4,0.5,0.6,0.7,0.8)
TRAIN_SEED=801337
TEST_SEED=1901337


@dataclass(frozen=True)
class Scene:
    detected: bool
    confidence: float
    truth: bool
    authentic: bool
    clock_valid: bool
    true_age: float
    receiver_age: float
    offset_error: float
    width: float

    @property
    def proof(self):
        # True offset zero, interval contains zero; width deliberately varies.
        return CaptureProof(sender_capture_s=100.,
            receiver_decision_s=100.+self.true_age,
            offset_lower_s=-self.offset_error,
            offset_upper_s=self.width-self.offset_error,
            trusted_clock_mapping=self.clock_valid,
            authenticated_frame=self.authentic,
            matched_session_and_frame=self.authentic)


def generate(seed,n,scenario):
    rng=random.Random(seed)
    burst={"nominal":0.0,"mixed":0.3,"burst":0.55}[scenario]
    rows=[]
    for _ in range(n):
        present=rng.random()<.77
        detected=rng.random()<(.91 if present else .13)
        confidence=(rng.betavariate(6.8,2.3) if present else rng.betavariate(3.5,5.2)) if detected else 0.
        x=rng.uniform(-1.75,1.75)
        velocity=rng.uniform(-1.5,1.5)
        direction=bearing(x+rng.gauss(0,.12))
        upstream=rng.uniform(.48,1.8) if rng.random()<burst else rng.uniform(.012,.14)
        # Unlike the prior stress test, receiver delays also cross candidate budgets.
        receiver=rng.uniform(.18,.85) if rng.random()<.20 else rng.uniform(.025,.18)
        age=upstream+receiver
        at_output=x+velocity*age
        truth=present and detected and abs(at_output)<=1.75 and bearing(at_output)==direction
        authentic=rng.random()>=.03
        clock_valid=rng.random()>=.05
        width=rng.uniform(.10,.24) if rng.random()<.10 else rng.uniform(.004,.09)
        error=rng.uniform(0,width)
        rows.append(Scene(detected,confidence,bool(truth),authentic,clock_valid,age,receiver,error,width))
    return rows


def decision(s,policy,age,score):
    if not s.detected:
        return False
    if policy!="without_provenance" and not s.authentic:
        return False
    if policy!="without_score_gate" and s.confidence<score:
        return False
    if policy=="confidence":
        return True
    if policy=="receiver_age":
        return s.receiver_age<=age
    if policy=="oracle_age":
        return s.true_age<=age
    if policy=="capture_bound":
        return release_remote_obstacle_warning(s.proof,confidence=s.confidence,
            config=GateConfig(max_age_s=age,min_confidence=score)).action=="GUIDE"
    if policy=="without_provenance":
        return s.clock_valid and s.width<=.1 and s.width-s.offset_error<=s.true_age and s.true_age+s.offset_error<=age
    if policy=="without_clock_gate":
        return s.true_age+s.offset_error<=age and s.width-s.offset_error<=s.true_age
    if policy=="without_age_gate":
        return s.clock_valid and s.width<=.1 and s.width-s.offset_error<=s.true_age
    if policy=="without_score_gate":
        return s.clock_valid and s.width<=.1 and s.width-s.offset_error<=s.true_age and s.true_age+s.offset_error<=age
    if policy=="point_age":
        # Midpoint estimate, same provenance/clock evidence as the full gate.
        return (s.clock_valid and s.width<=.1 and
                0<=s.true_age+s.offset_error-s.width/2<=age)
    raise ValueError(policy)


def evaluate(scenes,policy,age,score):
    tp=fp=tn=fn=unauth=0
    for s in scenes:
        issued=decision(s,policy,age,score)
        unauth+=int(issued and not s.authentic)
        if issued:
            tp+=int(s.truth);fp+=int(not s.truth)
        else:
            fn+=int(s.truth);tn+=int(not s.truth)
    n=len(scenes)
    return dict(n=n,tp=tp,fp=fp,tn=tn,fn=fn,unauthenticated_issued=unauth,
                unsupported_per_frame=fp/n,valid_recall=tp/(tp+fn) if tp+fn else None,
                unsupported_per_issued=fp/(tp+fp) if tp+fp else None,
                coverage=(tp+fp)/n,cost=(2*fp+fn)/n)


def tune(scenes,policy):
    # Predeclared loss: two units for an unsupported warning, one for a
    # withheld supported warning. Not a clinically calibrated cost.
    candidates=[]
    for age in ((0.5,) if policy=="confidence" else AGES):
        for score in SCORES:
            result=evaluate(scenes,policy,age,score)
            candidates.append((result["cost"],-result["coverage"],age,score))
    _,_,age,score=min(candidates)
    return age,score


def write_csv(path,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)


def run(train_runs,test_runs,frames,out):
    if min(train_runs,test_runs)<2 or frames<10:
        raise ValueError("at least two runs and ten scenes per run")
    out.mkdir(parents=True,exist_ok=True)
    rows=[];params=[];summary=[]
    for si,scenario in enumerate(SCENARIOS):
        # Scenario-specific tuning assumes regime knowledge; not an online selector.
        training=[s for i in range(train_runs) for s in generate(TRAIN_SEED+si*100000+i*337,frames,scenario)]
        chosen={p:tune(training,p) for p in BASELINES}
        chosen.update({p:chosen["capture_bound"] for p in ABLATIONS})
        for policy,(age,score) in chosen.items():
            params.append(dict(scenario=scenario,policy=policy,max_age_s=age,min_score=score,
                               train_runs=train_runs,training_scenes=len(training),
                               tuning="full_thresholds_frozen" if policy in ABLATIONS else "train_cost_grid"))
        local=[]
        for i in range(test_runs):
            seed=TEST_SEED+si*100000+i*337
            scenes=generate(seed,frames,scenario)
            for policy,(age,score) in chosen.items():
                result=evaluate(scenes,policy,age,score)
                local.append(dict(scenario=scenario,run=i,seed=seed,policy=policy,max_age_s=age,min_score=score,**result))
        rows.extend(local)
        for policy in chosen:
            g=[r for r in local if r["policy"]==policy]
            summary.append(dict(scenario=scenario,policy=policy,runs=len(g),
                **{k:statistics.mean(r[k] for r in g if r[k] is not None)
                   if any(r[k] is not None for r in g) else None
                   for k in ("unsupported_per_frame","valid_recall","unsupported_per_issued","coverage","cost")},
                unauthenticated_issued=sum(r["unauthenticated_issued"] for r in g)))
    comparisons=[]
    for scenario in SCENARIOS:
        for policy in BASELINES+ABLATIONS:
            if policy=="capture_bound":continue
            for metric in ("unsupported_per_frame","valid_recall","coverage","cost"):
                left={r["run"]:r[metric] for r in rows if r["scenario"]==scenario and r["policy"]==policy}
                right={r["run"]:r[metric] for r in rows if r["scenario"]==scenario and r["policy"]=="capture_bound"}
                if None in left.values() or None in right.values():continue
                comparisons.append(dict(scenario=scenario,baseline=policy,metric=metric,**paired(left,right)))
    for name,data in (("tuned_parameters.csv",params),("heldout_runs.csv",rows),("summary.csv",summary),("paired_deltas.csv",comparisons)):
        write_csv(out/name,data)
    manifest=dict(evidence="heldout_synthetic_warning_simulation_not_physical",
        git_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        train_seed=TRAIN_SEED,test_seed=TEST_SEED,train_runs=train_runs,test_runs=test_runs,
        frames_per_run=frames,test_scenes=3*test_runs*frames,policy_evaluations=len(rows)*frames,
        run_rows=len(rows),comparisons=len(comparisons),objective="2*FP+FN per scene",
        sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob("*.csv"))})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest))
    for row in summary:
        print(json.dumps(row))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--train-runs",type=int,default=10)
    p.add_argument("--test-runs",type=int,default=30)
    p.add_argument("--frames",type=int,default=1000)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    run(a.train_runs,a.test_runs,a.frames,a.out)
