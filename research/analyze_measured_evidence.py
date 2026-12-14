"""Run-level paired statistics and plots for verified WVAB software artifacts.

Use one exact source revision; do not pool hosts or count frames as independent
replicates. Small-n bootstrap intervals are exploratory, not device guarantees.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified(directory, revision, expected_type):
    m=json.loads((directory/"manifest.json").read_text())
    if m.get("git_commit")!=revision or m.get("evidence")!=expected_type:
        raise ValueError(f"provenance mismatch: {directory}")
    for name,digest in m["sha256"].items():
        if Path(name).name!=name or sha(directory/name)!=digest:
            raise ValueError(f"checksum mismatch: {name}")
    return m


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def paired(left, right, seed=515, replicates=10000):
    if set(left)!=set(right) or len(left)<2:
        raise ValueError("unmatched or insufficient independent run pairs")
    diffs=[right[i]-left[i] for i in sorted(left)]
    if not all(math.isfinite(x) for x in diffs):
        raise ValueError("nonfinite difference")
    rng=random.Random(seed)
    boots=sorted(statistics.mean(rng.choices(diffs,k=len(diffs))) for _ in range(replicates))
    return dict(n_pairs=len(diffs),left_mean=statistics.mean(left.values()),
                right_mean=statistics.mean(right.values()),delta=statistics.mean(diffs),
                ci95_low=boots[int(.025*(replicates-1))],
                ci95_high=boots[int(.975*(replicates-1))],
                min_delta=min(diffs),max_delta=max(diffs))


def group(rows, keys):
    result=defaultdict(list)
    for row in rows:
        result[tuple(row[k] for k in keys)].append(row)
    return result


def compare(rows, left, right, field):
    grouped=group(rows,("mode","run"))
    def means(mode):
        values={}
        for (m,run),g in grouped.items():
            if m!=mode:
                continue
            if any(r[field]=="" for r in g):
                raise ValueError("missing measurement")
            values[int(run)]=statistics.mean(float(r[field]) for r in g)
        return values
    return paired(means(left),means(right))


def analyze(software, longer, revision):
    u=verified(software/"udp-v2",revision,"measured_python_v2_data_chunks_ipv4_loopback_not_end_to_end")
    d=verified(software/"durable-replay",revision,"host_filesystem_durable_frame_admission_not_device_e2e")
    f=verified(software/"receiver-faults",revision,"production_receiver_in_process_generated_faults")
    p=verified(longer,revision,"paced_in_process_software_receiver_linux_not_device")
    raw=read_csv(software/"udp-v2/raw_frames.csv")
    udp=read_csv(software/"udp-v2/run_summary.csv")
    dur=read_csv(software/"durable-replay/commit_timings.csv")
    faults=read_csv(software/"receiver-faults/fault_frames.csv")
    profile=read_csv(longer/"resource_timeseries.csv")
    for rows,m in ((raw,u),(dur,d),(faults,f),(profile,p)):
        if len(rows)!=m["rows"]:
            raise ValueError("manifest row count mismatch")
    # Verify per-run UDP aggregates against raw frame outcomes.
    grouped=group(raw,("mode","frame_bytes","injected_loss","run"))
    if len(grouped)!=len(udp):
        raise ValueError("UDP summary group mismatch")
    summary_keys=set()
    for row in udp:
        key=tuple(row[k] for k in ("mode","frame_bytes","injected_loss","run"))
        if key in summary_keys:
            raise ValueError("duplicate UDP group")
        summary_keys.add(key)
        g=grouped[key]
        if len(g)!=int(row["frames"]) or sum(int(x["complete"]) for x in g)!=int(row["complete"]):
            raise ValueError("UDP completion discrepancy")
        if abs(int(row["complete"])/len(g)-float(row["completion_rate"]))>1e-12:
            raise ValueError("UDP completion-rate discrepancy")
    output=[]
    def add(family,condition,metric,result):
        output.append(dict(family=family,condition=condition,metric=metric,**result))
    for (size,loss),g in sorted(group(udp,("frame_bytes","injected_loss")).items(),key=lambda x:(int(x[0][0]),float(x[0][1]))):
        for metric in ("completion_rate","mean_complete_ms","p95_complete_ms","p99_complete_ms","useful_mbps"):
            # Missing completed-frame latencies remain missing; no imputation.
            if any(row[metric]=="" for row in g):
                continue
            add("udp",f"{int(size)//1024} KiB / {float(loss)*100:g}% loss",metric,
                compare(g,"plain_control","aes_gcm_v2",metric))
    for row in dur:
        row["elapsed_ms"]=float(row["elapsed_ns"])/1e6
    add("commit","durable vs legacy","elapsed_ms",compare(dur,"legacy","durable","elapsed_ms"))
    for row in profile:
        if int(row["completed"])+int(row["missed_slots"])!=int(row["scheduled_slots"]):
            raise ValueError("pacing accounting mismatch")
    for (rate,),g in sorted(group(profile,("target_fps",)).items(),key=lambda x:int(x[0][0])):
        runs=[]
        for (mode,run),v in group(g,("mode","run")).items():
            if len(v)!=p["seconds_per_run"] or len({x["second"] for x in v})!=len(v):
                raise ValueError("resource interval count mismatch")
            wall=sum(float(x["wall_s"]) for x in v)
            runs.append(dict(mode=mode,run=run,
                fps=sum(int(x["completed"]) for x in v)/wall,
                cpu_pct=100*sum(float(x["cpu_s"]) for x in v)/wall,
                max_rss_mib=max(int(x["rss_kib"]) for x in v)/1024,
                miss_fraction=sum(int(x["missed_slots"]) for x in v)/sum(int(x["scheduled_slots"]) for x in v)))
        for metric in ("fps","cpu_pct","max_rss_mib","miss_fraction"):
            add("long_profile",f"{rate} FPS",metric,compare(runs,"legacy","durable",metric))
    if any(int(r["completed"])!=int(r["expected"]) for r in faults):
        raise ValueError("fault outcome discrepancy")
    return output,udp,profile


def plots(out,results,udp,profile):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                        "svg.fonttype":"none","figure.dpi":150})
    def save(fig,name):
        fig.tight_layout()
        for ext in ("svg","png"):
            fig.savefig(out/f"{name}.{ext}",dpi=300,bbox_inches="tight")
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,3.8))
    for size,mark in [(8192,"o"),(32768,"s"),(98304,"^")]:
        g=[r for r in udp if int(r["frame_bytes"])==size and r["mode"]=="aes_gcm_v2"]
        losses=sorted({float(r["injected_loss"]) for r in g})
        ax.plot([100*x for x in losses],[100*statistics.mean(float(r["completion_rate"]) for r in g if float(r["injected_loss"])==x) for x in losses],marker=mark,label=f"{size//1024} KiB")
    ax.set(xlabel="Injected packet omission (%)",ylabel="Completed frames (%)",ylim=(-2,102))
    ax.legend(frameon=False);ax.grid(axis="y",alpha=.25)
    save(fig,"packet_completion")
    fig,ax=plt.subplots(figsize=(6,3.8))
    g=[r for r in results if r["family"]=="udp" and r["metric"]=="mean_complete_ms" and r["condition"].endswith("0% loss")]
    # Match exactly zero omission, not 20% or 50%.
    g=[r for r in g if r["condition"].split(" / ")[1]=="0% loss"]
    for i,r in enumerate(g):
        ax.plot([r["ci95_low"],r["ci95_high"]],[i,i],color="black")
        ax.scatter(r["delta"],i,marker="o")
    ax.set_yticks(range(len(g)),[r["condition"].split(" / ")[0] for r in g])
    ax.axvline(0,color="gray",linestyle="--")
    ax.set_xlabel("Secure minus plain mean latency (ms)")
    save(fig,"paired_transport_latency")
    fig,ax=plt.subplots(figsize=(6,3.8))
    for (mode,rate),g in sorted(group(profile,("mode","target_fps")).items()):
        by=group(g,("second",))
        seconds=sorted(int(k[0]) for k in by)
        ax.plot(seconds,[statistics.mean(float(r["rss_kib"])/1024 for r in by[(str(s),)]) for s in seconds],label=f"{mode}, {rate} FPS")
    ax.set(xlabel="Elapsed interval (s)",ylabel="Mean sampled process RSS (MiB)")
    ax.legend(frameon=False,fontsize=8)
    save(fig,"resource_rss_timeseries")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--software",type=Path,required=True)
    parser.add_argument("--longer",type=Path,required=True)
    parser.add_argument("--revision",required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    rows,udp,profile=analyze(a.software,a.longer,a.revision)
    target=a.out/"paired_run_statistics.csv"
    with target.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plots(a.out,rows,udp,profile)
    files=sorted(p for p in a.out.iterdir() if p.is_file() and p.name!="manifest.json")
    manifest=dict(source_revision=a.revision,analysis="paired-run percentile bootstrap, exploratory small n",
                  replicates=10000,seed=515,comparisons=len(rows),
                  sha256={p.name:sha(p) for p in files})
    (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest))
    for r in rows:
        if r["family"]!="udp" or r["condition"].endswith(" / 0% loss") and r["metric"]=="mean_complete_ms":
            print(json.dumps(r))


if __name__=="__main__":
    main()
