# Executed v2 software measurement evidence — 2026-12-14

Measured source commit: `825a8f318040398b1dbf05bd4caef88a200ac63d`.
[Successful workflow](https://github.com/smshagor-dev/wireless-Vision-Aid-for-the-blind/actions/runs/49297397871)
and [raw artifact](https://github.com/smshagor-dev/wireless-Vision-Aid-for-the-blind/actions/runs/49297397871/artifacts/16755968034)
(90-day retention). Archive downloaded and the two CSV SHA-256 values matched
the manifest. Preserve the ZIP separately for long-term publication archiving.
Raw frame rows: 15,000; run-summary rows: 150; five repeats per mode/size/loss,
100 measured frames per repeat after five warmup frames. No observed socket
errors. Targeted tests: 21 passed. Python 3.12.16; PyCryptodome 3.23.0;
Linux x86_64 Azure-hosted runner, four logical CPUs. CPU model not recorded.

## No-injected-loss measurements

Each cell averages the corresponding run-level statistic across five runs.
Completed-frame elapsed time includes harness packet construction, encryption
if enabled, serial IPv4 loopback send/receive, decryption and reassembly.
It is not camera-to-audio latency. Throughput is useful synthetic payload
bits per summed elapsed time; not maximum network link throughput.

| Payload KiB | Mode | Mean ms | Mean run p50 ms | Mean run p95 ms | Mean run p99 ms | Useful Mbit/s |
|---:|---|---:|---:|---:|---:|---:|
| 8 | Plain control | 0.035 | 0.034 | 0.039 | 0.050 | 1926.967 |
| 8 | AES-GCM v2 | 0.544 | 0.537 | 0.605 | 0.664 | 120.497 |
| 32 | Plain control | 0.132 | 0.131 | 0.143 | 0.150 | 1991.116 |
| 32 | AES-GCM v2 | 2.177 | 2.155 | 2.460 | 2.602 | 120.602 |
| 96 | Plain control | 0.387 | 0.387 | 0.408 | 0.419 | 2040.492 |
| 96 | AES-GCM v2 | 6.300 | 6.224 | 6.719 | 7.011 | 124.855 |

These are mean run-level percentiles, not pooled percentiles; with only 100
frames per run the p99 is exploratory and should not be treated as a stable
tail bound.

| Payload KiB | Mean secure encode ms/frame | Mean secure decode ms/frame |
|---:|---:|---:|
| 8 | 0.2232 | 0.2725 |
| 32 | 0.8917 | 1.0931 |
| 96 | 2.5810 | 3.1761 |

## Injected packet omission and frame completion

Completed frames out of 500 per size/loss/mode. Both modes have the same
counts because they use paired omission masks and common chunk size.

| Payload KiB | 0% | 1% | 5% | 20% | 50% |
|---:|---:|---:|---:|---:|---:|
| 8 | 500 | 472 | 379 | 125 | 3 |
| 32 | 500 | 398 | 156 | 2 | 0 |
| 96 | 500 | 257 | 18 | 0 | 0 |

This demonstrates the sensitivity of complete-frame delivery to missing
chunks in the harness. It does not show real Wi-Fi packet-loss rates or
the complete production receiver's recovery behavior.

## Finite policy conformance

256 Boolean valuations; 65,536 ordered valuation pairs; zero model
violations; 224 STOP, 29 DEGRADED and 3 GUIDANCE_AVAILABLE valuations.
This is exhaustive for the specified memoryless abstraction, not a proof of
physical safety, asynchronous publication timing, or entire application.

## Integrity

- raw_frames.csv: `98e447bb30663bb9464551deaa48aef281570636d4faa127cb712591a2e3c0e1`
- run_summary.csv: `d89a220ba982cffcbc49993abb568e4f4c79e35bf63a716ec9eccf49618d7d88`
- GitHub-uploaded ZIP digest: `70627a23b0f6bb7e74a068e3dbda1c02971400d56d4908b8b9192147730232a4`

No actual power, on-device memory, camera, Android, audible TTS or
physical navigation results are asserted. The whole benchmark process
peak RSS was 47,392 KiB on this Linux runner, not device runtime memory.
Physical validation, full integration, and updated scientific literature
and novelty assessment are outstanding.
