"""Opt-in durable, non-wrapping receive watermark for one credential epoch.

SQLite transactions serialize updates across processes. The store never
evicts sessions; exhaustion requires explicit key/token rotation and a new
database. No claim is made for deleted/rolled-back storage or unseen packets.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from core.udp_auth_state import MAX_AUTH_COUNTER
from core.udp_protocol import MAX_DATA_FRAME_ID, MAX_SESSION_ID


class DurableReplayStore:
    def __init__(self, path, max_sessions=4096):
        self.path = Path(path)
        self.max_sessions = int(max_sessions)
        if self.max_sessions < 1:
            raise ValueError("positive session limit required")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS metadata (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, capacity INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO metadata VALUES (1, 1, ?)", (self.max_sessions,))
            if db.execute("SELECT version, capacity FROM metadata WHERE id=1").fetchone() != (1, self.max_sessions):
                raise RuntimeError("durable replay schema or capacity mismatch")
            db.execute("CREATE TABLE IF NOT EXISTS sessions (sid INTEGER PRIMARY KEY, counter TEXT NOT NULL, next_frame INTEGER NOT NULL)")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def record_if_fresh(self, session_id, auth_counter, next_frame_id):
        sid, counter, next_id = int(session_id), int(auth_counter), int(next_frame_id)
        if not (1 <= sid <= MAX_SESSION_ID and 1 <= counter <= MAX_AUTH_COUNTER
                and 0 <= next_id <= MAX_DATA_FRAME_ID):
            raise ValueError("invalid auth fields")
        with self._transaction() as db:
            row = db.execute("SELECT counter, next_frame FROM sessions WHERE sid=?", (sid,)).fetchone()
            if row is None:
                if db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= self.max_sessions:
                    return False
                db.execute("INSERT INTO sessions VALUES (?,?,?)", (sid, str(counter), next_id))
                return True
            if counter <= int(row[0]):
                return False
            if next_id < row[1]:
                # Consume the fresh auth counter but do not lower the watermark.
                db.execute("UPDATE sessions SET counter=? WHERE sid=?", (str(counter), sid))
                return False
            db.execute("UPDATE sessions SET counter=?, next_frame=? WHERE sid=?", (str(counter), next_id, sid))
            return True

    def record_completed_frame(self, session_id, frame_id):
        sid, fid = int(session_id), int(frame_id)
        if not (1 <= sid <= MAX_SESSION_ID and 0 <= fid <= MAX_DATA_FRAME_ID):
            raise ValueError("invalid frame fields")
        with self._transaction() as db:
            row = db.execute("SELECT next_frame FROM sessions WHERE sid=?", (sid,)).fetchone()
            if row is None or fid < row[0]:
                return False
            # Deliberately disallow serial wrap within the same session.
            # MAX_DATA_FRAME_ID + 1 is an exhausted-session sentinel.
            db.execute("UPDATE sessions SET next_frame=? WHERE sid=?", (fid+1, sid))
            return True
