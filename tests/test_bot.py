"""The Discord glue's reporting path, with fake Discord objects (no network)."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import discord

from isample import bot as botmod
from isample.inbox import Outcome


class FakeMessage:
    def __init__(self, mid, fetch_error=None):
        self.id = mid
        self.reactions = []
        self.added = []
        self.replies = []
        self.channel = SimpleNamespace(fetch_message=self._fetch)
        self._fetch_error = fetch_error

    async def _fetch(self, mid):
        raise self._fetch_error

    async def add_reaction(self, e):
        self.added.append(e)

    async def remove_reaction(self, e, who):
        pass

    async def reply(self, text, mention_author=False):
        self.replies.append(text)
        return SimpleNamespace(id=999)


def make_worker(reply_id=None):
    w = botmod.Worker.__new__(botmod.Worker)
    w.my_reaction = {}
    w.store = SimpleNamespace(reply_id=lambda mid: reply_id, set_reply_id=lambda mid, rid: None)
    return w


def http_error(status):
    return discord.HTTPException(SimpleNamespace(status=status, reason="x"), "boom")


def test_report_survives_discord_errors_and_still_notifies(monkeypatch):
    notes = []
    monkeypatch.setattr(botmod.system, "notify", lambda t, m: notes.append(m))
    monkeypatch.setattr(botmod.Worker, "user", property(lambda self: None))
    msg = FakeMessage(1, fetch_error=http_error(503))
    w = make_worker(reply_id=55)
    asyncio.run(w._report(msg, Outcome(1, "✅", 'saved as "a.wav"', [Path("/s/a.wav")])))
    assert notes == ["Saved a.wav"] and msg.added == ["✅"]
