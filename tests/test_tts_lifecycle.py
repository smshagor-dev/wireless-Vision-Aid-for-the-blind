import csv
import logging
import queue
import threading
import time

from core.udp_runtime import UDPVisionServer


def server(tmp_path):
    s = UDPVisionServer.__new__(UDPVisionServer)
    s.enable_tts = True
    s.audio_trace_path = ""
    s.audio_event_path = str(tmp_path/"events.csv")
    s.speech_queue = queue.Queue(maxsize=1)
    s.tts_stop = threading.Event()
    s.logger = logging.getLogger("tts-test")
    return s


def events(s):
    with open(s.audio_event_path, newline="") as f:
        return list(csv.DictReader(f))


def test_replacement_and_engine_return(tmp_path):
    s = server(tmp_path)
    s._current_capture_context = (1, 1, None)
    s._speak("first private text")
    s._current_capture_context = (1, 2, None)
    s._speak("second private text")
    class Engine:
        def say(self, text):
            assert text == "second private text"
        def runAndWait(self):
            s.tts_stop.set()
    s.tts_engine = Engine()
    s._tts_worker()
    rows = events(s)
    assert [(r["frame_id"],r["event"]) for r in rows] == [
        ("1","enqueued"),("1","dropped_replaced"),("2","enqueued"),
        ("2","engine_call_start"),("2","engine_return")]
    assert "private text" not in open(s.audio_event_path).read()


def test_stale_item_not_sent_to_engine(tmp_path, monkeypatch):
    s = server(tmp_path)
    monkeypatch.setenv("WVAB_UDP_TTS_STALE_MS","1")
    s.speech_queue.put(("stale",time.monotonic()-1,(1,1,None)))
    original = s._trace_speech_event
    def trace(payload,event,timestamp=None):
        original(payload,event,timestamp)
        s.tts_stop.set()
    s._trace_speech_event = trace
    s._tts_worker()
    assert [r["event"] for r in events(s)] == ["dropped_stale"]
