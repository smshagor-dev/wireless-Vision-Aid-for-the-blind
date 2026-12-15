# Current-version WVAB software measurement protocol

## Evidence tiers and acceptance criteria

1. **Executed software**: current v2 Python production chunk encoder and receiver
   decrypt method, real UDP loopback, known byte payloads, paired control.
   Reassembly and deterministic pre-send packet omission are in the harness, not
   the complete production receive loop. Do not equate omission with measured Wi-Fi
   packet loss. No camera, JPEG, detector, Android, TTS, session handshake, or
   radio is timed. Plaintext is an isolated experimental control.
2. **Bounded policy verification**: exhaustively compare the production pure
   navigation snapshot policy with a Boolean abstraction; examine every ordered
   pair of valuations for immediate logical revocation and conditional recovery.
   This is not a proof of asynchronous pipeline timing, sensor validity, or human
   safety; early camera/pose checks and publication I/O are separate.
3. **Physical data not yet collected**: ESP32-CAM + Raspberry Pi and Android;
   actual camera-exposure-to-acoustic-onset (independent synchronized audio/video
   instrumentation), capture/encode/transport/decrypt/inference/queue/speech
   stages, sustained throughput, jitter, real loss and reordering, per-process
   RSS, CPU/GPU, and external inline power meter. Pair identical scenes and
   network fault schedules; randomize order, record hardware/firmware/build IDs
   and clock error, keep raw records and failed trials. Do not substitute queue
   timestamps or host loopback for measured acoustic onset.

## Reproduce
From repository root, install requirements-ci.txt, then:

    python -m research.check_navigation_contract --out evidence/navigation_model.json
    python -m research.benchmark_secure_udp_v2 --runs 5 --frames 100 --out evidence/udp-v2

The benchmark uses 8, 32, 96 KiB synthetic frames, 0/1/5/20/50% independent
injected omission, common chunk sizes and matched seeded masks, alternating
mode order across runs, 5 warmup frames per case. Raw per-frame timings and
per-run summaries include completed-only nearest-rank p50/p95/p99, completion
rate, encode and decode times, wire/useful throughput, and host metadata/hash
manifest. Missing completion latency is blank; do not impute failed frames.
Run-level replication, not individual chunks or frames, is the primary
statistical unit. The process RSS is a whole-harness high-water mark, not a
per-mode measurement or device footprint. Power is intentionally unreported.

Do not cite numerical results until the workflow for the exact commit succeeds
and artifacts have been inspected. Keep the prior historical and synthetic
simulation results separately labeled. A stronger novelty/literature review
and full physical validation are still required before broad claims.
