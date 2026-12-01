from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from isample.inbox import Inbox, Incoming, reaction_for
from isample.pipeline import UrlResult
from isample.store import Store
from isample.urls import extract_post_urls, instagram_links

OWNER, OTHER, CHAN = 1, 2, 100
URL_AAA = "https://www.instagram.com/reel/AAA/?igsh=x"
URL_BBB = "https://www.instagram.com/p/BBB/"
NORM_AAA = "https://www.instagram.com/reel/AAA/"
NORM_BBB = "https://www.instagram.com/p/BBB/"
PROFILE = "https://instagram.com/someacct/"
T0 = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)


def url_for(i):
    return f"https://www.instagram.com/reel/R{i}/"


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "s.sqlite", tmp_path / "index.csv")


@pytest.fixture
def calls():
    return []


@pytest.fixture
def results():
    return {}  # shortcode -> UrlResult


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def inbox(store, calls, results, clock):
    def process(ref):
        calls.append(ref.url)
        return results.get(ref.shortcode) or UrlResult("saved", f'saved as "{ref.shortcode}.wav"',
                                                       [Path(f"/s/{ref.shortcode}.wav")], [Path(f"/s/{ref.shortcode}.wav")])
    return Inbox(store, process, OWNER, CHAN, clock=clock)


@pytest.mark.parametrize("st,emoji", [(["pending", "saved"], "⏳"), (["retry", "failed"], "🔁"),
                                      (["failed", "saved"], "❌"), (["saved", "saved"], "✅")])
def test_reaction_for(st, emoji):
    assert reaction_for(st) == emoji


def test_instagram_links_keep_message_order():
    text = f"{PROFILE} then {URL_AAA}"
    assert [x if isinstance(x, str) else x.shortcode for x in instagram_links(text)] == [PROFILE, "AAA"]
    assert extract_post_urls(text)[0].shortcode == "AAA"


def test_ignores_other_authors_channels_and_plain_text(inbox, calls):
    assert inbox.handle(Incoming(1, OTHER, CHAN, URL_AAA)) is None
    assert inbox.handle(Incoming(1, OWNER, 999, URL_AAA)) is None
    assert inbox.handle(Incoming(1, OWNER, CHAN, "hello https://youtube.com/x")) is None
    assert calls == []


def test_single_saved(inbox):
    out = inbox.handle(Incoming(5, OWNER, CHAN, URL_AAA))
    assert out.reaction == "✅" and out.reply == 'saved as "AAA.wav"' and out.saved == [Path("/s/AAA.wav")]


def test_mixed_message(inbox, results):
    results["BBB"] = UrlResult("retry", "will retry: HTTP Error 429")
    out = inbox.handle(Incoming(5, OWNER, CHAN, f"{URL_AAA} and {PROFILE} and {URL_BBB}"))
    assert out.reaction == "🔁"
    assert out.reply.splitlines() == ['saved as "AAA.wav"', f"not a post or reel: {PROFILE}",
                                      "will retry: HTTP Error 429"]


def test_only_non_post_link_fails(inbox, calls):
    out = inbox.handle(Incoming(5, OWNER, CHAN, PROFILE))
    assert out.reaction == "❌" and out.reply == f"not a post or reel: {PROFILE}" and calls == []


def test_backlog_handled_once_in_caller_order(inbox, calls):
    for i in (3, 1, 2):
        inbox.handle(Incoming(i, OWNER, CHAN, url_for(i)))
    assert inbox.handle(Incoming(2, OWNER, CHAN, url_for(2))) is None
    assert calls == [url_for(3), url_for(1), url_for(2)]


def test_crash_leaves_pending_then_resume(store, inbox, clock):
    def boom(ref):
        raise RuntimeError("crash")

    crashing = Inbox(store, boom, OWNER, CHAN, clock=clock)
    with pytest.raises(RuntimeError):
        crashing.handle(Incoming(7, OWNER, CHAN, URL_AAA))
    assert store.pending() == [(7, NORM_AAA)]
    out = inbox.resume(7, [NORM_AAA])
    assert out.reaction == "✅" and store.pending() == []


def test_handle_of_recorded_message_with_pending_resumes(store, inbox, calls):
    store.record_message(8, [NORM_AAA])
    out = inbox.handle(Incoming(8, OWNER, CHAN, URL_AAA))
    assert out.reaction == "✅" and calls == [NORM_AAA]


def test_retry_then_success_reply_covers_all_urls(inbox, results):
    results["BBB"] = UrlResult("retry", "will retry: blocked")
    inbox.handle(Incoming(9, OWNER, CHAN, f"{URL_AAA} {URL_BBB}"))
    results["BBB"] = UrlResult("saved", 'saved as "BBB.wav"', [Path("/s/BBB.wav")], [Path("/s/BBB.wav")])
    out = inbox.resume(9, [NORM_BBB])
    assert out.reaction == "✅" and out.reply.splitlines() == ['saved as "AAA.wav"', 'saved as "BBB.wav"']
    assert out.saved == [Path("/s/BBB.wav")]


def test_gives_up_after_seven_days(store, inbox, results, clock):
    results["AAA"] = UrlResult("retry", "will retry: login required")
    inbox.handle(Incoming(10, OWNER, CHAN, URL_AAA))
    clock.now = T0 + timedelta(days=6)
    assert inbox.resume(10, [NORM_AAA]).reaction == "🔁"
    clock.now = T0 + timedelta(days=7)
    out = inbox.resume(10, [NORM_AAA])
    assert out.reaction == "❌" and out.reply == "failed: login required"
    assert store.url_states(10)[NORM_AAA].status == "failed"


# --- helpers the Discord glue uses
def test_needs_work(inbox, store):
    assert inbox.needs_work(Incoming(1, OWNER, CHAN, URL_AAA))
    assert not inbox.needs_work(Incoming(1, OTHER, CHAN, URL_AAA))
    assert not inbox.needs_work(Incoming(1, OWNER, CHAN, "no links"))
    inbox.handle(Incoming(1, OWNER, CHAN, URL_AAA))
    assert not inbox.needs_work(Incoming(1, OWNER, CHAN, URL_AAA))


def test_still_due_filters_out_processed_retries(inbox, results, clock):
    results["AAA"] = UrlResult("retry", "will retry: x")
    inbox.handle(Incoming(1, OWNER, CHAN, URL_AAA))
    assert inbox.still_due(1, [NORM_AAA], timedelta(hours=3)) == []
    clock.now = T0 + timedelta(hours=3)
    assert inbox.still_due(1, [NORM_AAA], timedelta(hours=3)) == [NORM_AAA]


def test_mark_crashed_turns_pending_into_retry(store, inbox):
    store.record_message(3, [NORM_AAA])
    out = inbox.mark_crashed(3, RuntimeError("boom"))
    assert out.reaction == "🔁" and out.reply == "will retry: internal error: RuntimeError: boom"
    assert store.url_states(3)[NORM_AAA].status == "retry"


def test_mark_crashed_during_retry_pushes_next_attempt_out(store, inbox, results, clock):
    results["AAA"] = UrlResult("retry", "will retry: x")
    inbox.handle(Incoming(4, OWNER, CHAN, URL_AAA))
    clock.now = T0 + timedelta(hours=3)
    assert inbox.still_due(4, [NORM_AAA], timedelta(hours=3)) == [NORM_AAA]
    inbox.mark_crashed(4, RuntimeError("boom"), [NORM_AAA])
    assert inbox.still_due(4, [NORM_AAA], timedelta(hours=3)) == []
    assert store.url_states(4)[NORM_AAA].first_failure_at == T0


# --- review fixes
def test_reaction_for_nothing_is_not_success():
    assert reaction_for([]) == "❌"


def test_admit_records_before_processing(store, inbox, calls):
    assert inbox.admit(Incoming(20, OWNER, CHAN, f"{URL_AAA} {PROFILE}"))
    assert calls == [] and store.pending() == [(20, NORM_AAA), (20, PROFILE)]
    assert not inbox.admit(Incoming(20, OWNER, CHAN, URL_AAA))       # already recorded
    assert not inbox.admit(Incoming(21, OTHER, CHAN, URL_AAA))
    assert not inbox.admit(Incoming(22, OWNER, CHAN, "no links"))
    out = inbox.handle(Incoming(20, OWNER, CHAN, f"{URL_AAA} {PROFILE}"))
    assert out.reaction == "❌" and out.reply.splitlines() == ['saved as "AAA.wav"', f"not a post or reel: {PROFILE}"]


def test_mark_crashed_gives_up_after_seven_days(store, inbox, clock):
    store.record_message(30, [NORM_AAA])
    inbox.mark_crashed(30, RuntimeError("bug"))
    clock.now = T0 + timedelta(days=7)
    out = inbox.mark_crashed(30, RuntimeError("bug"), [NORM_AAA])
    assert out.reaction == "❌" and out.reply == "failed: internal error: RuntimeError: bug"


def test_mark_crashed_with_nothing_recorded_is_visible(inbox):
    out = inbox.mark_crashed(31, ValueError("bad"))
    assert out.reaction == "❌" and out.reply == "failed: internal error: ValueError: bad"
