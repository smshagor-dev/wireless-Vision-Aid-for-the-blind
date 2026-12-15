# Mobile measurement and longer paced software runs

## Corrected pacing
The preliminary f6d2c39 five-second workload counted 453 legacy 30-FPS frames
across three runs where the intended schedule had 450 slots. Floating point
boundary accumulation was the cause. The new implementation indexes slots
with integers and asserts completed + missed == scheduled each second.
Do not pool the old and corrected measurements. Run:
`python -m research.profile_sustained_receiver --runs 3 --seconds 60 --rates 30 60 --out evidence/long-profile`.
This is 12 independent one-minute processes, not a continuous endurance or
device test. Observe per-second RSS and missed deadlines; do not infer
absence of memory leaks from a finite run.

## Android opt-in
Build from mobile/flutter with
`flutter build apk --release --dart-define=WVAB_RESEARCH_TELEMETRY=true`.
Follow the existing ONNX model export and Android bootstrap instructions.
The standard release build leaves telemetry disabled. Capture only
`WVAB_RESEARCH ` records from the app's Flutter logcat tag and PID in a fresh
process per run; start recording before workload and stop before process
restart. Record APK hash, source commit, Android version, device model,
test conditions and clock metadata. Avoid recording unrelated logcat data.

Spans include admitted phone / ESP32 processing, tensor-to-detections
including disposal, and TTS plugin calls. RSS is process-wide Dart
ProcessInfo.currentRss where supported; unsupported values are null.
These spans are not frame-ID-correlated across stages, do not include
rejected camera callbacks, and cannot determine camera exposure-to-audio
latency. Plugin success (result 1) is not audible speech proof.
Use independent external acoustic instrumentation for that endpoint.
No physical-device data is available until runs are performed.

Parse filtered log:
`python -m research.parse_mobile_telemetry --log mobile.log --out evidence/mobile --apk-sha256 HASH --device-model MODEL --android-version VERSION --source-revision SHA`.
Use a separate output directory per process. No transcripts, object labels,
images or camera credentials are intentionally emitted. Preserve raw filtered
log and generated CSV with hashes; missing records may reflect logcat loss.
