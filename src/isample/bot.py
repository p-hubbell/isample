"""Thin Discord glue: gateway events -> one job queue -> Inbox (in a worker thread) -> reactions/replies."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import date

import discord

from . import media, system
from .config import APP_DIR, Config
from .inbox import Inbox, Incoming, Outcome, now_utc
from .pipeline import clean_tmp, process_post
from .store import Store

log = logging.getLogger(__name__)

STATUS_EMOJI = ("⏳", "🔁", "❌", "✅")
RETRY_CHECK_SECONDS = 15 * 60
UPDATE_SECONDS = 24 * 60 * 60
FIRST_RUN_HISTORY = 50
DISCORD_LIMIT = 2000


@dataclass
class PostJob:  # a message seen live or in history
    message: discord.Message


@dataclass
class ResumeJob:  # pending URLs after a crash, or retries that came due
    msg_id: int
    urls: list[str]


@dataclass
class UpdateJob:
    pass


def _incoming(m: discord.Message) -> Incoming:
    return Incoming(m.id, m.author.id, m.channel.id, m.content)


def _group(rows: list[tuple[int, str]]) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for msg_id, url in rows:
        out.setdefault(msg_id, []).append(url)
    return out


class Worker(discord.Client):
    def __init__(self, cfg: Config, store: Store, inbox: Inbox) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.cfg = cfg
        self.store = store
        self.inbox = inbox
        self.queue: asyncio.Queue = asyncio.Queue()
        self.catchup_lock = asyncio.Lock()
        self.catchup_failed = False
        self.my_reaction: dict[int, str] = {}

    # --- lifecycle
    async def setup_hook(self) -> None:
        # No job has run yet, so leftovers in tmp are from a crash and safe to delete.
        await asyncio.to_thread(clean_tmp, self.cfg.samples_dir)
        self.queue.put_nowait(UpdateJob())  # startup update runs before catch-up work
        for coro in (self._consume(), self._retry_loop(), self._update_loop()):
            asyncio.create_task(coro)

    async def on_ready(self) -> None:
        log.info("connected as %s", self.user)
        await self._catch_up()

    async def on_resumed(self) -> None:
        log.info("gateway resumed")
        await self._catch_up()

    async def on_message(self, message: discord.Message) -> None:
        if self.inbox.accepts(_incoming(message)):
            self.inbox.admit(_incoming(message))  # recorded before queueing: survives a restart
            self.queue.put_nowait(PostJob(message))

    # --- catch-up and timers
    async def _channel(self) -> discord.abc.Messageable:
        return self.get_channel(self.cfg.channel_id) or await self.fetch_channel(self.cfg.channel_id)

    async def _catch_up(self) -> None:
        async with self.catchup_lock:
            try:
                channel = await self._channel()
                for msg_id, urls in _group(self.store.pending()).items():
                    self.queue.put_nowait(ResumeJob(msg_id, urls))
                # The history mark only moves as history is read and recorded; live messages never move
                # it, so a failed or interrupted catch-up resumes where it stopped.
                mark = self.store.history_mark()
                if mark is None:  # first run: the newest N messages, processed oldest first
                    history = [m async for m in channel.history(limit=FIRST_RUN_HISTORY)][::-1]
                else:
                    history = [m async for m in channel.history(
                        after=discord.Object(id=mark), oldest_first=True, limit=None)]
                n = 0
                for m in history:
                    if self.inbox.accepts(_incoming(m)):
                        self.inbox.admit(_incoming(m))
                        self.queue.put_nowait(PostJob(m))
                    self.store.set_history_mark(m.id)
                    n += 1
                self.store.mark_all_retries_due()
                self._enqueue_due()
                self.catchup_failed = False
                log.info("catch-up read %d history messages", n)
            except Exception:
                self.catchup_failed = True
                log.exception("catch-up failed; retrying on the next reconnect or 15-minute timer")

    def _enqueue_due(self) -> None:
        for msg_id, urls in _group(self.store.due_retries(now_utc(), self.cfg.retry_interval)).items():
            self.queue.put_nowait(ResumeJob(msg_id, urls))

    async def _retry_loop(self) -> None:
        while True:
            await asyncio.sleep(RETRY_CHECK_SECONDS)
            if self.catchup_failed:
                await self._catch_up()
            self._enqueue_due()

    async def _update_loop(self) -> None:
        while True:
            await asyncio.sleep(UPDATE_SECONDS)
            self.queue.put_nowait(UpdateJob())

    # --- the single consumer
    async def _consume(self) -> None:
        while True:
            job = await self.queue.get()
            try:
                await self._run(job)
            except Exception:
                log.exception("job failed: %r", job)
            finally:
                self.queue.task_done()

    async def _run(self, job: PostJob | ResumeJob | UpdateJob) -> None:
        if isinstance(job, UpdateJob):
            ok = await asyncio.to_thread(media.update_ytdlp)
            log.info("yt-dlp update %s", "ok" if ok else "failed")
            if ok:
                self.store.mark_all_retries_due()
                self._enqueue_due()
            return

        if isinstance(job, PostJob):
            message, msg_id = job.message, job.message.id
            if not self.inbox.needs_work(_incoming(message)):
                return
            urls: list[str] = []
            work = lambda: self.inbox.handle(_incoming(message))  # noqa: E731
        else:
            msg_id = job.msg_id
            urls = self.inbox.still_due(msg_id, job.urls, self.cfg.retry_interval)
            if not urls:
                return
            message = await self._fetch(msg_id)
            work = lambda: self.inbox.resume(msg_id, urls)  # noqa: E731

        await self._set_reaction(message, "⏳")
        try:
            outcome = await asyncio.to_thread(work)
        except Exception as e:
            log.exception("processing message %s crashed", msg_id)
            outcome = await asyncio.to_thread(self.inbox.mark_crashed, msg_id, e, urls)
        if outcome is not None:
            await self._report(message, outcome)

    # --- Discord side effects
    async def _fetch(self, msg_id: int) -> discord.Message | None:
        try:
            return await (await self._channel()).fetch_message(msg_id)
        except discord.NotFound:
            return None  # message deleted: still process, just nothing to react to

    async def _set_reaction(self, message: discord.Message | None, emoji: str) -> None:
        if message is None:
            return
        mine = {str(r.emoji) for r in message.reactions if r.me} | {self.my_reaction.get(message.id, "")}
        for old in mine:
            if old in STATUS_EMOJI and old != emoji:
                try:
                    await message.remove_reaction(old, self.user)
                except discord.HTTPException:
                    pass
        try:
            await message.add_reaction(emoji)
            self.my_reaction[message.id] = emoji
        except discord.HTTPException:
            log.warning("could not react to %s", message.id)

    async def _report(self, message: discord.Message | None, outcome: Outcome) -> None:
        for path in outcome.saved:  # first: the sample exists whatever Discord does next
            await asyncio.to_thread(system.notify, "iSample", f"Saved {path.name}")
        await self._set_reaction(message, outcome.reaction)
        text = outcome.reply if len(outcome.reply) <= DISCORD_LIMIT else outcome.reply[: DISCORD_LIMIT - 1] + "…"
        if message is not None and text:
            try:
                await self._reply(message, text)
            except discord.HTTPException:
                log.warning("could not post or edit the reply for %s", message.id)

    async def _reply(self, message: discord.Message, text: str) -> None:
        rid = self.store.reply_id(message.id)
        if rid:
            try:
                existing = await message.channel.fetch_message(rid)
                if existing.content != text:
                    await existing.edit(content=text)
                return
            except discord.NotFound:
                pass  # reply was deleted: post a new one
        try:
            sent = await message.reply(text, mention_author=False)
            self.store.set_reply_id(message.id, sent.id)
        except discord.HTTPException:
            log.warning("could not reply to %s", message.id)


def supervise(once, *, sleep=time.sleep, delay: int = 30) -> None:
    """Keep the worker up where nothing else restarts it (Windows); Ctrl-C still stops it."""
    while True:
        try:
            once()
        except Exception:
            log.exception("worker stopped; restarting in %d s", delay)
        else:
            log.warning("worker exited; restarting in %d s", delay)
        sleep(delay)


def run(cfg: Config, *, keep_alive: bool = False) -> None:
    store = Store(APP_DIR / "state.sqlite", cfg.index_csv)

    def process(ref):
        return process_post(ref, store=store, samples_dir=cfg.samples_dir, cookies_browser=cfg.cookies_browser,
                            today=date.today())

    inbox = Inbox(store, process, cfg.owner_id, cfg.channel_id, give_up_after=cfg.give_up_after)

    def once() -> None:
        Worker(cfg, store, inbox).run(system.get_token(), log_handler=None)

    if keep_alive:
        supervise(once)
    else:
        once()
