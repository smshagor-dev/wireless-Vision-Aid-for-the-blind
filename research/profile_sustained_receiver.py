"""Paced software receiver profiling in fresh Linux processes.

Generated 32 KiB payloads; actual AES-GCM encoder and receiver admission,
assembly and commit. No socket, detector, camera, Android, audio or power
measurement. RSS includes Python and both software endpoints.
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from Crypto.Cipher import AES
from core.durable_replay import DurableReplayStore
from core.udp_protocol import NONCE_SIZE,TAG_SIZE,pack_header
from core.udp_runtime import encode_data_chunk
from research.benchmark_receiver_faults import receiver, auth, ADDR, SESSION


def rss_kib():
    return int(Path("/proc/self/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")//1024


def run_case(mode, fps, seconds, run):
    key=os.urandom(32)
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        s=receiver(path/"legacy.json",key)
        if mode=="durable":
            s.replay_state=DurableReplayStore(path/"durable.sqlite")
        assert auth(s,key,next_frame=1)[0]
        frame=bytes(range(256))*128
        parts=[frame[i:i+1408] for i in range(0,len(frame),1408)]
        buffers={}
        frame_id=0
        def process():
            nonlocal frame_id
            frame_id+=1
            base=frame_id.to_bytes(8,"big")+bytes(4)
            completed=False
            for i,part in enumerate(parts):
                h=pack_header(SESSION,frame_id,len(parts),i,len(part)+NONCE_SIZE+TAG_SIZE)
                p=encode_data_chunk(AES,key,h,part,base,i)
                status,decoded=s._ingest_data_chunk(buffers,ADDR,h,p)
                if status=="complete":
                    if decoded!=frame or not s._commit_completed_frame(buffers,ADDR,SESSION,frame_id):
                        raise AssertionError("frame admission failed")
                    completed=True
            if not completed:
                raise AssertionError("incomplete frame")
        for _ in range(10):
            process()
        start=time.perf_counter()
        period=1/fps
        for interval in range(seconds):
            begin=time.perf_counter()
            cpu0=time.process_time()
            count=missed=0
            elapsed_ns=[]
            end=start+interval+1
            # Integer slots partition the schedule exactly; floating point
            # timestamps are only used to wait for each scheduled slot.
            for slot in range(interval*fps,(interval+1)*fps):
                deadline=start+slot/fps
                now=time.perf_counter()
                if now<deadline:
                    time.sleep(deadline-now)
                    now=time.perf_counter()
                if now>=deadline+period:
                    missed+=1
                    continue
                t=time.perf_counter_ns()
                process()
                elapsed_ns.append(time.perf_counter_ns()-t)
                count+=1
            assert count+missed==fps
            remaining=end-time.perf_counter()
            if remaining>0:
                time.sleep(remaining)
            wall=time.perf_counter()-begin
            cpu=time.process_time()-cpu0
            rows.append(dict(mode=mode,target_fps=fps,run=run,second=interval+1,
                             completed=count,missed_slots=missed,scheduled_slots=fps,wall_s=wall,
                             cpu_s=cpu,cpu_one_core_pct=100*cpu/wall,
                             rss_kib=rss_kib(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                             mean_frame_ms=statistics.mean(elapsed_ns)/1e6 if elapsed_ns else None))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path)
    p.add_argument("--runs",type=int,default=3)
    p.add_argument("--seconds",type=int,default=5)
    p.add_argument("--case",choices=("legacy","durable"))
    p.add_argument("--fps",type=int,default=30)
    p.add_argument("--run",type=int,default=0)
    p.add_argument("--rates",type=int,nargs="+",default=[30,60])
    a=p.parse_args()
    if min(a.runs,a.seconds,a.fps,*a.rates)<1 or len(set(a.rates))!=len(a.rates):
        p.error("positive parameters required")
    if a.case:
        print(json.dumps(run_case(a.case,a.fps,a.seconds,a.run)))
        return
    if a.out is None:
        p.error("--out required")
    a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for run in range(a.runs):
        modes=("legacy","durable") if run%2==0 else ("durable","legacy")
        for fps in a.rates:
            for mode in modes:
                raw=subprocess.check_output([sys.executable,"-m","research.profile_sustained_receiver",
                    "--case",mode,"--fps",str(fps),"--seconds",str(a.seconds),"--run",str(run)],text=True)
                rows.extend(json.loads(raw))
    raw=a.out/"resource_timeseries.csv"
    with raw.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary={}
    for mode in ("legacy","durable"):
        for fps in a.rates:
            groups=[[r for r in rows if r["mode"]==mode and r["target_fps"]==fps and r["run"]==run] for run in range(a.runs)]
            summary[f"{mode}_{fps}"]={
                "runs":len(groups),"completed":sum(r["completed"] for g in groups for r in g),
                "missed_slots":sum(r["missed_slots"] for g in groups for r in g),
                "scheduled_slots":sum(r["scheduled_slots"] for g in groups for r in g),
                "rss_change_kib_by_run":[g[-1]["rss_kib"]-g[0]["rss_kib"] for g in groups],
                "mean_run_fps":statistics.mean(sum(r["completed"] for r in g)/sum(r["wall_s"] for r in g) for g in groups),
                "mean_run_cpu_one_core_pct":statistics.mean(100*sum(r["cpu_s"] for r in g)/sum(r["wall_s"] for r in g) for g in groups),
                "max_sample_rss_kib":max(r["rss_kib"] for g in groups for r in g),
                "max_process_peak_rss_kib":max(r["peak_rss_kib"] for g in groups for r in g)}
    report=a.out/"summary.json"
    report.write_text(json.dumps(summary,indent=2)+"\n")
    manifest=dict(evidence="paced_in_process_software_receiver_linux_not_device",
                  git_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  platform=platform.platform(),python=platform.python_version(),rows=len(rows),
                  runs=a.runs,seconds_per_run=a.seconds,target_rates=a.rates,frame_bytes=32768,logical_cpus=os.cpu_count(),
                  cpu_model=next((x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name")),"unknown"),
                  sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (raw,report)})
    (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest))
    print(json.dumps(summary))


if __name__=="__main__":
    main()
