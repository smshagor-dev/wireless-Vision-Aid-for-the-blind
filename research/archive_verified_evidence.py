"""Stage exact extracted generated evidence from fixed workflow sources.

No credentials, personal or camera data. The separate archive branch contains
only whitelisted artifacts; no force push, no main/PR merge.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

REVISION="47b02d172145b2202a48f16c2814ab519cabf14e"
FOLDERS={
    "software/udp-v2":{"raw_frames.csv","run_summary.csv"},
    "software/durable-replay":{"commit_timings.csv","summary.json"},
    "software/receiver-faults":{"fault_frames.csv","summary.json"},
    "software/resource-profile":{"resource_timeseries.csv","summary.json"},
    "longer":{"resource_timeseries.csv","summary.json"},
    "analysis":{"paired_run_statistics.csv","packet_completion.png","packet_completion.svg",
                "paired_transport_latency.png","paired_transport_latency.svg",
                "resource_rss_timeseries.png","resource_rss_timeseries.svg"},
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stage(source,out):
    if out.exists():
        raise ValueError("archive destination must not exist")
    out.mkdir(parents=True)
    archived={}
    def copy(relative):
        p=source/relative
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"missing regular file {relative}")
        dest=out/relative
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
        archived[str(relative)]=digest(dest)
    for folder,names in FOLDERS.items():
        relative=Path(folder)
        m=json.loads((source/relative/"manifest.json").read_text())
        if m.get("source_revision" if folder=="analysis" else "git_commit")!=REVISION:
            raise ValueError("revision mismatch")
        if set(m["sha256"])!=names:
            raise ValueError(f"unexpected manifest entries: {folder}")
        for name in sorted(names):
            p=relative/name
            if digest(source/p)!=m["sha256"][name]:
                raise ValueError(f"checksum mismatch {p}")
            copy(p)
        copy(relative/"manifest.json")
    for p in ("software/durable_model.json","software/navigation_model.json"):
        copy(Path(p))
    manifest=dict(measured_revision=REVISION,source_runs=[49404877256,49412582622],
        artifact_ids=[16814323272,16815013594,16818118024],scope="generated software evidence; not physical data",
        sha256=dict(sorted(archived.items())))
    (out/"ARCHIVE_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    (out/"README.md").write_text("# WVAB generated software research archive\n\n"
        "Exact extracted files from the three fixed GitHub Actions artifacts. "
        "Check ARCHIVE_MANIFEST.json for per-file SHA-256. Source revision: "+REVISION+
        ". No device, human or acoustic measurements. The original ZIP packaging is not preserved.\n")
    print(json.dumps(manifest))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    stage(a.input,a.out)
