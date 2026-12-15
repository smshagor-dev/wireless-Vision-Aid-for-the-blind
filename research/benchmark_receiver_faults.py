"""Production v2 admission/assembly fault experiment with generated inputs.

No camera, radio, inference, or audio. Actual production auth/decrypt/assembly
and completed-frame bookkeeping are exercised, with in-process datagram
delivery (no socket). Keys are ephemeral per run and never exported.
"""
import argparse
import csv
import hashlib
import json
import logging
import os
import platform
import random
import resource
import subprocess
import tempfile
import time
from collections import OrderedDict, Counter
from pathlib import Path

from Crypto.Cipher import AES
from core.udp_auth_state import ReplayStateStore, encode_auth_payload
from core.udp_protocol import AUTH_FRAME_ID, NONCE_SIZE, TAG_SIZE, pack_header
from core.udp_runtime import encode_data_chunk
from udp_streaming import UDPVisionServer

ADDR = ("127.0.0.1", 9999)
SESSION = 101
TOKEN = "generated-isolated-research-token"
SCENARIOS = ("nominal", "reordered", "duplicate", "tampered_then_valid",
             "missing_chunk", "completed_replay", "unauthenticated_source")


def receiver(path, key):
    server = UDPVisionServer.__new__(UDPVisionServer)
    server.require_auth = server.encrypt_udp = True
    server.udp_key, server.AES, server.auth_token = key, AES, TOKEN
    server.auth_ttl_s = 3600.
    server.sessions, server.last_completed_frame = {}, {}
    server.retired_sessions, server.seen_auth_nonces = OrderedDict(), OrderedDict()
    server.last_valid_packet_mono = time.monotonic()
    server.replay_state = ReplayStateStore(path)
    server.logger = logging.getLogger("research.receiver")
    return server


def auth(server, key, counter=1, next_frame=1):
    plain = encode_auth_payload(TOKEN, counter, next_frame)
    header = pack_header(SESSION, AUTH_FRAME_ID, 0, 0, NONCE_SIZE+TAG_SIZE+len(plain))
    payload = encode_data_chunk(AES, key, header, plain, os.urandom(NONCE_SIZE), 0)
    return server._handle_auth(SESSION, header, payload, ADDR), header, payload


def run_case(scenario, run, frames, seed):
    rng = random.Random(seed + run)
    key = os.urandom(32)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"replay.json"
        server = receiver(path, key)
        started = time.perf_counter_ns()
        accepted, header, payload = auth(server, key)
        auth_ns = time.perf_counter_ns()-started
        if not accepted:
            raise AssertionError("fresh session denied")
        restarted = receiver(path, key)
        if restarted._handle_auth(SESSION, header, payload, ADDR):
            raise AssertionError("retained auth replay accepted after restart")
        buffers = {}
        for fid in range(1, frames+1):
            data = rng.randbytes(4096)
            parts = [data[i:i+1024] for i in range(0,len(data),1024)]
            packets = []
            nonce = fid.to_bytes(8,"big") + bytes(4)
            for i, part in enumerate(parts):
                hdr = pack_header(SESSION,fid,len(parts),i,NONCE_SIZE+TAG_SIZE+len(part))
                packets.append((ADDR,hdr,encode_data_chunk(AES,key,hdr,part,nonce,i)))
            schedule = list(packets)
            if scenario == "reordered":
                schedule = list(reversed(schedule))
            elif scenario == "duplicate":
                schedule.insert(1, schedule[0])
            elif scenario == "tampered_then_valid":
                addr,hdr,p = packets[1]
                schedule.insert(1,(addr,hdr,p[:-1]+bytes([p[-1]^1])))
            elif scenario == "missing_chunk":
                schedule.pop(1)
            elif scenario == "completed_replay":
                schedule += packets
            elif scenario == "unauthenticated_source":
                schedule = [(("127.0.0.1",9998),hdr,p) for _,hdr,p in packets]
            counts = Counter()
            accepted_frames = 0
            started = time.perf_counter_ns()
            cpu_started = time.process_time_ns()
            for addr,hdr,p in schedule:
                status, reconstructed = server._ingest_data_chunk(buffers,addr,hdr,p)
                counts[status] += 1
                if status == "complete":
                    if reconstructed != data:
                        raise AssertionError("corrupted frame accepted")
                    accepted_frames += 1
                    server._commit_completed_frame(buffers,addr,SESSION,fid)
            elapsed = time.perf_counter_ns()-started
            cpu_ns = time.process_time_ns()-cpu_started
            expected = 0 if scenario in ("missing_chunk","unauthenticated_source") else 1
            if accepted_frames != expected:
                raise AssertionError((scenario,fid,accepted_frames,expected,counts))
            if scenario == "tampered_then_valid" and counts["invalid_crypto"] != 1:
                raise AssertionError("tamper not rejected")
            if scenario == "completed_replay" and counts["replay"] != len(parts):
                raise AssertionError("completed replay not rejected")
            if len(buffers)>8:
                raise AssertionError("inflight bound violated")
            rows.append(dict(scenario=scenario,run=run,frame=fid,datagrams=len(schedule),
                             expected=expected,completed=accepted_frames,
                             invalid_crypto=counts["invalid_crypto"],replays=counts["replay"],
                             duplicates=counts["duplicate"],unauthenticated=counts["unauthenticated"],
                             inflight=len(buffers),elapsed_ns=elapsed,cpu_ns=cpu_ns,
                             auth_ns_run=auth_ns))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--runs",type=int,default=5)
    parser.add_argument("--frames",type=int,default=200)
    parser.add_argument("--seed",type=int,default=20261214)
    args=parser.parse_args()
    if args.runs<1 or args.frames<1:
        parser.error("positive run/frame counts required")
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[row for run in range(args.runs) for scenario in SCENARIOS
          for row in run_case(scenario,run,args.frames,args.seed)]
    raw=args.out/"fault_frames.csv"
    with raw.open("w",newline="",encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary={}
    for scenario in SCENARIOS:
        group=[r for r in rows if r["scenario"]==scenario]
        summary[scenario]={k:sum(r[k] for r in group) for k in (
            "datagrams","expected","completed","invalid_crypto","replays","duplicates","unauthenticated")}
        summary[scenario]["frames"]=len(group)
        summary[scenario]["max_inflight"]=max(r["inflight"] for r in group)
        summary[scenario]["mean_elapsed_ms"]=sum(r["elapsed_ns"] for r in group)/len(group)/1e6
        summary[scenario]["mean_cpu_ms"]=sum(r["cpu_ns"] for r in group)/len(group)/1e6
    report=args.out/"summary.json"
    report.write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    manifest=dict(evidence="production_receiver_in_process_generated_faults",
                  git_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  platform=platform.platform(),python=platform.python_version(),seed=args.seed,
                  runs=args.runs,frames_per_case=args.frames,rows=len(rows),
                  retained_auth_replay_checks=args.runs*len(SCENARIOS),
                  peak_process_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  rss_scope="whole harness; KiB on Linux, bytes on macOS",
                  sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (raw,report)})
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest))
    print(json.dumps(summary))


if __name__=="__main__":
    main()
