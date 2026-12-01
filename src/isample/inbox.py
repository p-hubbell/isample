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
    if "failed" in st:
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
        line = f"will retry: internal error: {type(error).__name__}: {error}"[:300]
        for u, s in self.store.url_states(msg_id).items():
            if s.status == "pending" or (u in urls and s.status == "retry"):
                self.store.set_status(msg_id, u, "retry", reason=line, now=now)
        return self.outcome(msg_id)

    def handle(self, msg: Incoming) -> Outcome | None:
        if not self.accepts(msg):
            return None
        if self.store.has_message(msg.id):
            pending = [u for u, s in self.store.url_states(msg.id).items() if s.status == "pending"]
            return self.resume(msg.id, pending) if pending else None
        links = instagram_links(msg.text)
        if not links:
            return None
        self.store.record_message(msg.id, [x.url if isinstance(x, PostRef) else x for x in links])
        now = self.clock()
        for x in links:
            if isinstance(x, str):
                self.store.set_status(msg.id, x, "failed", reason=NOT_A_POST + x, now=now)
        return self.resume(msg.id, [x.url for x in links if isinstance(x, PostRef)])

    def resume(self, msg_id: int, urls: list[str]) -> Outcome:
        new: list[Path] = []
        for url in urls:
            ref = parse_post_url(url)
            if ref is None:
                continue
            result = self.process(ref)
            new += result.new
            now = self.clock()
            if result.status == "retry":
                self.store.set_status(msg_id, url, "retry", reason=result.line, now=now)
                first = self.store.url_states(msg_id)[url].first_failure_at
                if first is not None and now - first >= self.give_up_after:
                    line = "failed: " + result.line.removeprefix("will retry: ")
                    self.store.set_status(msg_id, url, "failed", reason=line, now=now)
            else:
                self.store.set_status(msg_id, url, result.status, reason=result.line, now=now)
        return self.outcome(msg_id, new)

    def outcome(self, msg_id: int, saved: list[Path] | None = None) -> Outcome:
        states = self.store.url_states(msg_id)
        reply = "\n".join(s.reason for s in states.values() if s.reason)
        return Outcome(msg_id, reaction_for(s.status for s in states.values()), reply, saved or [])
