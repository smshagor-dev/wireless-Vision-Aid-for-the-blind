"""Measured Python v2 data-chunk benchmark on isolated IPv4 loopback.

Uses the same encoder as UDPCameraClient and UDPVisionServer._decrypt_chunk.
The harness supplies known synthetic byte frames and reassembles them itself.
It excludes session authentication, camera, codec, detector, mobile and TTS.
Plaintext is an isolated comparison only; never change production defaults.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import platform
import random
import resource
import socket
import statistics
import subprocess
import time
from pathlib import Path

from Crypto.Cipher import AES
from Crypto import __version__ as crypto_version
from core.udp_protocol import (HEADER_SIZE, MAX_UDP_PAYLOAD, NONCE_SIZE,
                               TAG_SIZE, pack_header, unpack_header, valid_frame_shape)
from core.udp_runtime import UDPVisionServer, encode_data_chunk


def percentile(values, p):
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * p) - 1)] if values else None


def run_case(mode, frame_bytes, loss, run, frames, seed):
    encrypted = mode == "aes_gcm_v2"
    rng = random.Random(seed + run * 1000003 + frame_bytes)
    key = os.urandom(32)
    server = UDPVisionServer.__new__(UDPVisionServer)
    server.encrypt_udp, server.AES, server.udp_key = encrypted, AES, key
    max_plain = MAX_UDP_PAYLOAD - HEADER_SIZE - (NONCE_SIZE + TAG_SIZE if encrypted else 0)
    # One common payload length for paired packet-loss masks across modes.
    chunk_size = MAX_UDP_PAYLOAD - HEADER_SIZE - NONCE_SIZE - TAG_SIZE
    assert chunk_size <= max_plain
    payloads = [rng.randbytes(frame_bytes) for _ in range(frames + 5)]
    rows = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rx:
        rx.bind(("127.0.0.1", 0))
        rx.settimeout(1.0)
        endpoint = rx.getsockname()
        for frame_id, data in enumerate(payloads):
            total = math.ceil(len(data) / chunk_size)
            # Unique nonce per frame; chunk indices occupy a separate counter.
            nonce = frame_id.to_bytes(8, "big") + bytes(4)
            entry = {"base_nonce": None}
            received = {}
            enc_ns = dec_ns = sent_bytes = dropped = wire_errors = 0
            started = time.perf_counter_ns()
            for index in range(total):
                plain = data[index * chunk_size:(index + 1) * chunk_size]
                header = pack_header(1, frame_id, total, index, len(plain) + (
                    NONCE_SIZE + TAG_SIZE if encrypted else 0))
                t = time.perf_counter_ns()
                payload = encode_data_chunk(AES, key, header, plain, nonce, index) if encrypted else plain
                enc_ns += time.perf_counter_ns() - t
                if rng.random() < loss:
                    dropped += 1
                    continue
                packet = header + payload
                sent_bytes += tx.sendto(packet, endpoint)
                try:
                    wire, _ = rx.recvfrom(MAX_UDP_PAYLOAD + 1)
                except socket.timeout:
                    wire_errors += 1
                    continue
                hdr = wire[:HEADER_SIZE]
                session, fid, count, idx, size = unpack_header(hdr)
                if (session, fid, count, idx) != (1, frame_id, total, index) or not valid_frame_shape(count, idx, size, len(wire)):
                    raise AssertionError("unexpected loopback packet")
                t = time.perf_counter_ns()
                received[idx] = server._decrypt_chunk(hdr, wire[HEADER_SIZE:], entry, idx)
                dec_ns += time.perf_counter_ns() - t
            complete = len(received) == total
            if complete and b"".join(received[i] for i in range(total)) != data:
                raise AssertionError("corrupted completed frame")
            elapsed = time.perf_counter_ns() - started
            if frame_id >= 5:
                rows.append(dict(mode=mode, frame_bytes=frame_bytes, injected_loss=loss, run=run,
                                 frame=frame_id-5, chunks=total, dropped_chunks=dropped,
                                 socket_errors=wire_errors, received_chunks=len(received),
                                 complete=int(complete), sent_bytes=sent_bytes, elapsed_ns=elapsed,
                                 encode_ns=enc_ns, decode_ns=dec_ns))
    return rows


def summarize(rows):
    groups = {}
    for row in rows:
        key = tuple(row[k] for k in ("mode", "frame_bytes", "injected_loss", "run"))
        groups.setdefault(key, []).append(row)
    result = []
    for (mode, size, loss, run), group in groups.items():
        complete = [r for r in group if r["complete"]]
        ms = [r["elapsed_ns"]/1e6 for r in complete]
        duration = sum(r["elapsed_ns"] for r in group)/1e9
        result.append(dict(mode=mode, frame_bytes=size, injected_loss=loss, run=run,
                           frames=len(group), complete=len(complete), completion_rate=len(complete)/len(group),
                           dropped_chunks=sum(r["dropped_chunks"] for r in group),
                           socket_errors=sum(r["socket_errors"] for r in group),
                           p50_complete_ms=percentile(ms,.5), p95_complete_ms=percentile(ms,.95),
                           p99_complete_ms=percentile(ms,.99),
                           mean_complete_ms=statistics.mean(ms) if ms else None,
                           useful_mbps=len(complete)*size*8/duration/1e6,
                           wire_mbps=sum(r["sent_bytes"] for r in group)*8/duration/1e6,
                           mean_encode_ms=statistics.mean(r["encode_ns"] for r in group)/1e6,
                           mean_decode_ms=statistics.mean(r["decode_ns"] for r in group)/1e6))
    return result


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--frames", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261214)
    args = parser.parse_args()
    if args.runs < 1 or args.frames < 1:
        parser.error("positive runs and frames required")
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for run in range(args.runs):
        modes = ("plain_control", "aes_gcm_v2") if run % 2 == 0 else ("aes_gcm_v2", "plain_control")
        for size in (8192, 32768, 98304):
            for loss in (0., .01, .05, .2, .5):
                for mode in modes:
                    rows.extend(run_case(mode, size, loss, run, args.frames, args.seed))
    files = [args.out/"raw_frames.csv", args.out/"run_summary.csv"]
    write_csv(files[0], rows)
    write_csv(files[1], summarize(rows))
    manifest = dict(evidence="measured_python_v2_data_chunks_ipv4_loopback_not_end_to_end",
                    git_commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                    python=platform.python_version(), pycryptodome=crypto_version,
                    platform=platform.platform(), cpu=platform.processor(),
                    logical_cpus=os.cpu_count(), runs=args.runs, frames_per_case=args.frames,
                    warmup_frames_per_case=5, seed=args.seed, rows=len(rows),
                    process_peak_rss_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    rss_unit="bytes on macOS, KiB on Linux; whole harness, not edge runtime",
                    sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
