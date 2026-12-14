"""Research-only TTS queue/synthesis timing; not acoustic delivery proof."""
from __future__ import annotations

import csv
import os
from pathlib import Path

FIELDS = (
    "session_id", "frame_id", "sender_capture_tick_us",
    "enqueue_receiver_monotonic_s", "tts_start_monotonic_s",
    "tts_engine_return_monotonic_s",
)


def record_tts_timing(
    path: str, *, session_id: int, frame_id: int,
    sender_capture_tick_us: int | None,
    enqueue_receiver_monotonic_s: float,
    tts_start_monotonic_s: float,
    tts_engine_return_monotonic_s: float,
) -> None:
    if not path:
        raise ValueError("TTS timing output path required")
    if not (enqueue_receiver_monotonic_s <= tts_start_monotonic_s
            <= tts_engine_return_monotonic_s):
        raise ValueError("nonmonotonic TTS event timestamps")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    is_new = not target.exists() or target.stat().st_size == 0
    fd = os.open(str(target), os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "a", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(dict(
            session_id=session_id, frame_id=frame_id,
            sender_capture_tick_us=sender_capture_tick_us
            if sender_capture_tick_us is not None else "",
            enqueue_receiver_monotonic_s=enqueue_receiver_monotonic_s,
            tts_start_monotonic_s=tts_start_monotonic_s,
            tts_engine_return_monotonic_s=tts_engine_return_monotonic_s,
        ))


# Optional lifecycle telemetry. The queue item timestamp associates all events;
# row order may differ from timestamp order when producer and consumer overlap.
import math
import threading

_EVENT_LOCK = threading.Lock()
EVENT_FIELDS = ("session_id", "frame_id", "sender_capture_tick_us",
                "enqueue_monotonic_s", "event", "event_monotonic_s")
EVENTS = frozenset(("enqueued", "dropped_replaced", "dropped_stale",
                    "dropped_queue_full", "engine_call_start",
                    "engine_return", "engine_error"))


def record_tts_event(path, *, session_id, frame_id, sender_capture_tick_us,
                     enqueue_monotonic_s, event, event_monotonic_s):
    if (event not in EVENTS or not math.isfinite(enqueue_monotonic_s)
            or not math.isfinite(event_monotonic_s)
            or event_monotonic_s < enqueue_monotonic_s):
        raise ValueError("invalid speech event")
    target = Path(path)
    with _EVENT_LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(target), os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=EVENT_FIELDS)
            if os.fstat(output.fileno()).st_size == 0:
                writer.writeheader()
            writer.writerow(dict(
                session_id=session_id, frame_id=frame_id,
                sender_capture_tick_us=sender_capture_tick_us,
                enqueue_monotonic_s=enqueue_monotonic_s, event=event,
                event_monotonic_s=event_monotonic_s,
            ))
