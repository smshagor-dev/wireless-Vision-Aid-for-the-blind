"""Convert opt-in WVAB logcat telemetry to validated CSV and manifest.

One input file per process/run; no inference or device measurements invented.
Unrelated logcat lines ignored. Duplicates and malformed matching rows fail.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

PREFIX="WVAB_RESEARCH "
FIELDS=("schema","sequence","stage","start_us","end_us","duration_us","success","rss_bytes")
STAGES={"onnx_tensor_to_detections","phone_admitted_frame_processing",
        "esp32_admitted_frame_processing","tts_plugin_call"}


def parse(lines):
    rows=[]
    seen=set()
    for line in lines:
        if PREFIX not in line:
            continue
        row=json.loads(line.split(PREFIX,1)[1])
        if set(row)!=set(FIELDS) or row["schema"]!=1 or row["stage"] not in STAGES:
            raise ValueError("invalid telemetry schema")
        if any(type(row[k]) is not int or row[k]<0 for k in ("sequence","start_us","end_us","duration_us")):
            raise ValueError("invalid numeric field")
        if row["sequence"]<1 or row["sequence"] in seen or row["duration_us"]!=row["end_us"]-row["start_us"]:
            raise ValueError("duplicate or inconsistent telemetry")
        if type(row["success"]) is not bool or (row["rss_bytes"] is not None and
            (type(row["rss_bytes"]) is not int or row["rss_bytes"]<=0)):
            raise ValueError("invalid outcome or RSS")
        seen.add(row["sequence"])
        rows.append(row)
    if not rows:
        raise ValueError("no research telemetry records")
    return sorted(rows,key=lambda r:r["sequence"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--log",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--apk-sha256",required=True)
    p.add_argument("--device-model",required=True)
    p.add_argument("--android-version",required=True)
    p.add_argument("--source-revision",required=True)
    a=p.parse_args()
    if len(a.apk_sha256)!=64 or any(c not in "0123456789abcdefABCDEF" for c in a.apk_sha256):
        p.error("valid APK SHA-256 required")
    rows=parse(a.log.read_text(encoding="utf-8").splitlines())
    a.out.mkdir(parents=True,exist_ok=True)
    target=a.out/"mobile_spans.csv"
    with target.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    manifest={"evidence":"operator_supplied_android_plugin_and_processing_spans",
              "rows":len(rows),"device_model":a.device_model,"android_version":a.android_version,
              "apk_sha256":a.apk_sha256,"source_revision":a.source_revision,
              "input_log_sha256":hashlib.sha256(a.log.read_bytes()).hexdigest(),
              "csv_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
              "limitations":"not acoustic onset; no source exposure clock; logcat may lose rows"}
    (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest))


if __name__=="__main__":
    main()
