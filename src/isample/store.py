"""SQLite state (messages, per-URL status, saved samples) plus the human-readable index.csv."""

from __future__ import annotations

import csv
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

UrlStatus = Literal["pending", "saved", "retry", "failed"]

INDEX_HEADER = ["filename", "url", "account", "caption", "bpm", "key", "saved"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, reply_id INTEGER);
CREATE TABLE IF NOT EXISTS urls (
    msg_id INTEGER NOT NULL, url TEXT NOT NULL, status TEXT NOT NULL, reason TEXT,
    first_failure_at TEXT, last_attempt_at TEXT, PRIMARY KEY (msg_id, url));
CREATE TABLE IF NOT EXISTS samples (
    path TEXT NOT NULL, url TEXT NOT NULL, shortcode TEXT NOT NULL, position INTEGER NOT NULL,
    account TEXT, caption TEXT, bpm INTEGER, key TEXT, saved TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER);
CREATE INDEX IF NOT EXISTS samples_by_post ON samples (shortcode, position);
"""


@dataclass
class SampleRecord:
    path: Path
    url: str
    shortcode: str
    position: int
    account: str | None
    caption: str | None
    bpm: int | None
    key: str | None
    saved: date


@dataclass
class UrlState:
    status: UrlStatus
    reason: str | None
    first_failure_at: datetime | None
    last_attempt_at: datetime | None


def _dt(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


class Store:
    """Thread-safe: the bot's event loop and its worker thread both call in."""

    def __init__(self, db_path: Path, index_csv: Path) -> None:
        self.db_path = Path(db_path)
        self.index_csv = Path(index_csv)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_csv.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.db_path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(_SCHEMA)

    def _q(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # --- messages
    def last_message_id(self) -> int | None:
        return self._q("SELECT MAX(id) FROM messages")[0][0]

    def has_message(self, msg_id: int) -> bool:
        return bool(self._q("SELECT 1 FROM messages WHERE id = ?", (msg_id,)))

    def record_message(self, msg_id: int, urls: list[str]) -> None:
        with self._lock:
            self._db.execute("BEGIN")
            try:
                self._db.execute("INSERT OR IGNORE INTO messages (id) VALUES (?)", (msg_id,))
                self._db.executemany(
                    "INSERT OR IGNORE INTO urls (msg_id, url, status) VALUES (?, ?, 'pending')",
                    [(msg_id, u) for u in urls])
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def reply_id(self, msg_id: int) -> int | None:
        rows = self._q("SELECT reply_id FROM messages WHERE id = ?", (msg_id,))
        return rows[0][0] if rows else None

    def set_reply_id(self, msg_id: int, reply_id: int) -> None:
        self._q("UPDATE messages SET reply_id = ? WHERE id = ?", (reply_id, msg_id))

    def history_mark(self) -> int | None:
        """Newest channel message catch-up has read (and recorded, if it had links)."""
        rows = self._q("SELECT value FROM meta WHERE key = 'history_mark'")
        return rows[0][0] if rows else None

    def set_history_mark(self, msg_id: int) -> None:
        self._q("INSERT INTO meta (key, value) VALUES ('history_mark', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = MAX(value, excluded.value)", (msg_id,))

    # --- per-URL status
    def set_status(self, msg_id: int, url: str, status: UrlStatus, *, reason: str | None = None,
                   now: datetime) -> None:
        ts = now.isoformat()
        self._q(
            """UPDATE urls SET status = ?, reason = ?, last_attempt_at = ?,
                   first_failure_at = CASE WHEN ? = 'retry' AND first_failure_at IS NULL THEN ?
                                           ELSE first_failure_at END
               WHERE msg_id = ? AND url = ?""",
            (status, reason, ts, status, ts, msg_id, url))

    def url_states(self, msg_id: int) -> dict[str, UrlState]:
        rows = self._q("SELECT url, status, reason, first_failure_at, last_attempt_at FROM urls "
                       "WHERE msg_id = ? ORDER BY rowid", (msg_id,))
        return {u: UrlState(s, r, _dt(f), _dt(a)) for u, s, r, f, a in rows}

    def pending(self) -> list[tuple[int, str]]:
        return [tuple(r) for r in self._q(
            "SELECT msg_id, url FROM urls WHERE status = 'pending' ORDER BY msg_id, rowid")]

    def due_retries(self, now: datetime, interval: timedelta) -> list[tuple[int, str]]:
        rows = self._q("SELECT msg_id, url, last_attempt_at FROM urls WHERE status = 'retry' "
                       "ORDER BY msg_id, rowid")
        return [(m, u) for m, u, a in rows if a is None or _dt(a) + interval <= now]

    def mark_all_retries_due(self) -> None:
        self._q("UPDATE urls SET last_attempt_at = NULL WHERE status = 'retry'")

    # --- samples
    def add_sample(self, rec: SampleRecord) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (str(rec.path), rec.url, rec.shortcode, rec.position, rec.account, rec.caption,
                 rec.bpm, rec.key, rec.saved.isoformat()))
            new = not self.index_csv.exists() or self.index_csv.stat().st_size == 0
            with self.index_csv.open("a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(INDEX_HEADER)
                w.writerow([rec.path.name, rec.url, rec.account or "", rec.caption or "",
                            "" if rec.bpm is None else rec.bpm, rec.key or "", rec.saved.isoformat()])

    def find_saved(self, shortcode: str, position: int) -> Path | None:
        rows = self._q("SELECT path FROM samples WHERE shortcode = ? AND position = ? ORDER BY rowid DESC",
                       (shortcode, position))
        for (p,) in rows:
            if Path(p).exists():
                return Path(p)
        return None
