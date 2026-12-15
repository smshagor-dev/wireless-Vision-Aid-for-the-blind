"""Measure durable admission cost versus legacy in-memory frame commit.

Production server methods; generated frame serials, no camera or radio.
Store setup and initial auth excluded; Linux host filesystem results only.
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from core.durable_replay import DurableReplayStore
from research.benchmark_receiver_faults import receiver, auth, ADDR, SESSION
from research.benchmark_secure_udp_v2 import percentile


def run_case(mode, run, frames):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        key=os.urandom(32)
        s=receiver(path/"legacy.json",key)
        if mode=="durable":
            s.replay_state=DurableReplayStore(path/"durable.sqlite")
        assert auth(s,key,next_frame=1)[0]
        rows=[]
        for fid in range(1,frames+6):
            start=time.perf_counter_ns()
            cpu=time.process_time_ns()
            accepted=s._commit_completed_frame({},ADDR,SESSION,fid)
            elapsed=time.perf_counter_ns()-start
            cpu=time.process_time_ns()-cpu
            if not accepted:
                raise AssertionError("fresh frame blocked")
            if fid>5:
                rows.append(dict(mode=mode,run=run,frame=fid-5,elapsed_ns=elapsed,cpu_ns=cpu))
        if mode=="durable":
            reopened=DurableReplayStore(path/"durable.sqlite")
            assert not reopened.record_completed_frame(SESSION,frames+5)
            assert not reopened.record_if_fresh(SESSION,2,1)
            assert reopened.record_if_fresh(SESSION,3,frames+6)
            assert reopened.record_completed_frame(SESSION,frames+6)
        return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--runs",type=int,default=5)
    p.add_argument("--frames",type=int,default=300)
    a=p.parse_args()
    if min(a.runs,a.frames)<1:
        p.error("positive sample counts required")
    a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for run in range(a.runs):
        modes=("legacy","durable") if run%2==0 else ("durable","legacy")
        for mode in modes:
            rows.extend(run_case(mode,run,a.frames))
    raw=a.out/"commit_timings.csv"
    with raw.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary={}
    for mode in ("legacy","durable"):
        groups=[[r for r in rows if r["mode"]==mode and r["run"]==i] for i in range(a.runs)]
        summary[mode]={
            "rows":sum(map(len,groups)),
            "mean_run_ms":statistics.mean(statistics.mean(r["elapsed_ns"]/1e6 for r in g) for g in groups),
            "mean_run_p95_ms":statistics.mean(percentile([r["elapsed_ns"]/1e6 for r in g],.95) for g in groups),
            "mean_run_p99_ms":statistics.mean(percentile([r["elapsed_ns"]/1e6 for r in g],.99) for g in groups),
            "mean_run_cpu_ms":statistics.mean(statistics.mean(r["cpu_ns"]/1e6 for r in g) for g in groups)}
    report=a.out/"summary.json"
    report.write_text(json.dumps(summary,indent=2)+"\n")
    manifest=dict(evidence="host_filesystem_durable_frame_admission_not_device_e2e",
                  git_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  platform=platform.platform(),python=platform.python_version(),runs=a.runs,
                  frames_per_run=a.frames,rows=len(rows),restart_checks=a.runs,
                  sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (raw,report)})
    (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest))
    print(json.dumps(summary))


if __name__=="__main__":
    main()
