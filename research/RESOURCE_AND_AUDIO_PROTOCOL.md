# Resource and speech evidence scope

Run on Linux: `python -m research.profile_sustained_receiver --runs 3 --seconds 5 --out evidence/resource-profile`.
Each fresh child uses 10 warmup frames and 32 KiB generated data, paced at
30 or 60 frames/s. Legacy and durable order alternates. CPU is process
CPU seconds divided by wall time (100% equals one fully utilized core).
RSS is Linux procfs current resident size, and peak RSS is getrusage.
Both endpoints are in the same process, no actual network, camera, model,
phone, GPU or physical power is involved. Five seconds is a short
steady-load probe, not proof of long-duration stability or absence of leaks.
Missed pacing slots are reported instead of accumulating an unbounded queue.

Optional `WVAB_RESEARCH_TTS_EVENT_PATH` emits frame-linked CSV lifecycle
events: enqueued, dropped_replaced, dropped_stale, dropped_queue_full,
engine_call_start, engine_return, engine_error. No transcript is logged.
Group by session/frame/enqueue timestamp and sort by monotonic event time,
not CSV order. A missing terminal event is incomplete/censored, e.g. process
shutdown. An engine return is not an acoustic onset or proof of audibility.
Use external synchronized microphone/visual instrumentation on real hardware
to measure actual capture-to-audio onset. Trace files should use private paths,
one process per file. Trace I/O adds overhead and should be reported.
