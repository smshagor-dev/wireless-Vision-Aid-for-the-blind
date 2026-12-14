# Verified software evidence — measured source 47b02d1

Measured source SHA: `47b02d172145b2202a48f16c2814ab519cabf14e`.
[Successful workflow](https://github.com/smshagor-dev/wireless-Vision-Aid-for-the-blind/actions/runs/49404877256).

Downloaded artifact ZIPs were inspected; all manifest-declared SHA-256 values
matched their respective CSV/JSON contents. Keep these ZIPs outside GitHub
Actions before the 90-day expiration. The repository currently stores this
index and reproducible analysis source, not permanent copies of raw ZIPs.

| Artifact | ZIP SHA-256 |
| --- | --- |
| [Software evidence](https://github.com/smshagor-dev/wireless-Vision-Aid-for-the-blind/actions/runs/49404877256/artifacts/16814323272) | `438fcc4bc0aa015cd129f1a2ae6172ce40609e5b4b278a1d44338a4360cbafed` |
| [Longer paced profile](https://github.com/smshagor-dev/wireless-Vision-Aid-for-the-blind/actions/runs/49404877256/artifacts/16815013594) | `8327af4e2057d42e10f2eadf548590839cdc50896a1d982c1fe45c6e158f24da` |

## Corrected one-minute workloads

12 independent one-minute processes, 3 runs per mode/rate, 720 one-second
records, 32,400 scheduled and completed synthetic frame slots, zero missed
slots on this Intel Xeon hosted runner. These are software-only results.
The separate five-second AMD-hosted workload had missed slots in durable
mode (29/450 at 30 FPS and 53/900 at 60 FPS); do not pool or hide the
different host conditions. Prior floating-point accounting results are superseded.

| Mode/rate | Completed/scheduled | Mean FPS | Mean one-core CPU % | Max sampled RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| legacy 30 | 5400/5400 | 30.0075 | 7.3423 | 29836 |
| legacy 60 | 10800/10800 | 60.0147 | 14.5269 | 29780 |
| durable 30 | 5400/5400 | 30.0072 | 8.5767 | 30364 |
| durable 60 | 10800/10800 | 60.0113 | 16.1605 | 30388 |

No physical Android/ESP32/Raspberry Pi performance or acoustic onset is
measured here. Short host runs do not establish leak-free stability.

## Analysis protocol

Use the matching source SHA, verify manifests, validate row counts and
slot accounting, and compare the same run index across modes. Bootstrap
10,000 paired run differences, not individual frames. Report mean difference,
exploratory percentile 95% interval, run count and observed difference range.
With only three/five run pairs, intervals are descriptive, not robust
population inference; no significance or safety claims. Missing completion
latencies are not imputed. Separate host configurations and evidence tiers.

The Flutter telemetry tests and analyzer passed on the measured source, but
the pre-existing widget suite timed out, so the APK gate did not execute.
No physical-device data is available.
