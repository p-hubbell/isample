"""Discord-agnostic message handling: which messages count, per-URL status, reaction and reply text."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable

from .pipeline import UrlResult
from .store import Store, UrlStatus
from .urls import PostRef, instagram_links, parse_post_url

log = logging.getLogger(__name__)

NOT_A_POST = "not a post or reel: "


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Incoming:
    id: int
    author_id: int
    channel_id: int
    text: str


@dataclass
class Outcome:
    msg_id: int
    reaction: str
    reply: str
    saved: list[Path] = field(default_factory=list)


def reaction_for(statuses: Iterable[UrlStatus]) -> str:
    st = set(statuses)
    if "pending" in st:
        return "⏳"
    if "retry" in st:
        return "🔁"
    if "failed" in st or not st:  # nothing recorded is never a success
        return "❌"
    return "✅"


class Inbox:
    def __init__(self, store: Store, process: Callable[[PostRef], UrlResult], owner_id: int, channel_id: int,
                 give_up_after: timedelta = timedelta(days=7), clock: Callable[[], datetime] = now_utc) -> None:
        self.store = store
        self.process = process
        self.owner_id = owner_id
        self.channel_id = channel_id
        self.give_up_after = give_up_after
        self.clock = clock

    def accepts(self, msg: Incoming) -> bool:
        return msg.channel_id == self.channel_id and msg.author_id == self.owner_id

    def admit(self, msg: Incoming) -> bool:
        """Record a new message's links as pending before any work, so a crash or restart can't lose it.

        True if it was newly recorded."""
        if not self.accepts(msg) or self.store.has_message(msg.id):
            return False
        links = instagram_links(msg.text)
        if not links:
            return False
        self.store.record_message(msg.id, [x.url if isinstance(x, PostRef) else x for x in links])
        return True

    def needs_work(self, msg: Incoming) -> bool:
        """Whether handle() would process anything (decides if the bot shows ⏳ first)."""
        if not self.accepts(msg):
            return False
        if self.store.has_message(msg.id):
            return any(s.status == "pending" for s in self.store.url_states(msg.id).values())
        return bool(instagram_links(msg.text))

    def still_due(self, msg_id: int, urls: list[str], retry_interval: timedelta) -> list[str]:
        """Drop URLs another queued job already handled (a retry job can be queued twice)."""
        now = self.clock()
        states = self.store.url_states(msg_id)
        out = []
        for u in urls:
            s = states.get(u)
            if s and (s.status == "pending" or (
                    s.status == "retry" and (s.last_attempt_at is None or s.last_attempt_at + retry_interval <= now))):
                out.append(u)
        return out

    def mark_crashed(self, msg_id: int, error: BaseException, urls: list[str] = ()) -> Outcome:
        """An unexpected error: pending URLs become retries so the give-up clock applies, never a silent stall."""
        now = self.clock()
        detail = f"internal error: {type(error).__name__}: {error}"[:280]
        states = self.store.url_states(msg_id)
        if not states:
            return Outcome(msg_id, "❌", f"failed: {detail}")
        for u, s in states.items():
            if s.status == "pending" or (u in urls and s.status == "retry"):
                self._set_retry(msg_id, u, detail, now)
        return self.outcome(msg_id)

    def _set_retry(self, msg_id: int, url: str, reason: str, now: datetime) -> None:
        """Store a temporary failure; after give_up_after since the first one it becomes permanent."""
        self.store.set_status(msg_id, url, "retry", reason=f"will retry: {reason}", now=now)
        first = self.store.url_states(msg_id)[url].first_failure_at
        if first is not None and now - first >= self.give_up_after:
            self.store.set_status(msg_id, url, "failed", reason=f"failed: {reason}", now=now)

    def handle(self, msg: Incoming) -> Outcome | None:
        if not self.accepts(msg):
            return None
        self.admit(msg)
        if not self.store.has_message(msg.id):
            return None
        pending = [u for u, s in self.store.url_states(msg.id).items() if s.status == "pending"]
        return self.resume(msg.id, pending) if pending else None

    def resume(self, msg_id: int, urls: list[str]) -> Outcome:
        new: list[Path] = []
        for url in urls:
            ref = parse_post_url(url)
            if ref is None:  # recorded as-is because it is not a post/reel link
                self.store.set_status(msg_id, url, "failed", reason=NOT_A_POST + url, now=self.clock())
                continue
            result = self.process(ref)
            new += result.new
            now = self.clock()
            if result.status == "retry":
                self._set_retry(msg_id, url, result.line.removeprefix("will retry: "), now)
            else:
                self.store.set_status(msg_id, url, result.status, reason=result.line, now=now)
        return self.outcome(msg_id, new)

    def outcome(self, msg_id: int, saved: list[Path] | None = None) -> Outcome:
        states = self.store.url_states(msg_id)
        reply = "\n".join(s.reason for s in states.values() if s.reason)
        return Outcome(msg_id, reaction_for(s.status for s in states.values()), reply, saved or [])
