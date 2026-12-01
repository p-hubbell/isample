import csv
from datetime import date, datetime, timedelta, timezone

import pytest

from isample.store import SampleRecord, Store

T0 = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "app" / "state.sqlite", tmp_path / "samples" / ".isample" / "index.csv")


def test_last_message_id_and_pending_order(store):
    assert store.last_message_id() is None
    store.record_message(20, ["u2"]); store.record_message(10, ["u1"])
    assert store.last_message_id() == 20 and store.pending() == [(10, "u1"), (20, "u2")]
    assert store.has_message(10) and not store.has_message(11)


def test_url_states_keep_message_order(store):
    store.record_message(1, ["b", "a"])
    assert list(store.url_states(1)) == ["b", "a"]


def test_retry_due_after_interval(store):
    store.record_message(1, ["u"]); store.set_status(1, "u", "retry", reason="blocked", now=T0)
    assert store.due_retries(T0 + timedelta(hours=2), timedelta(hours=3)) == []
    assert store.due_retries(T0 + timedelta(hours=3), timedelta(hours=3)) == [(1, "u")]
    store.set_status(1, "u", "retry", reason="blocked", now=T0 + timedelta(hours=3))
    st = store.url_states(1)["u"]
    assert st.first_failure_at == T0 and st.last_attempt_at == T0 + timedelta(hours=3) and st.reason == "blocked"


def test_mark_all_retries_due(store):
    store.record_message(1, ["u"]); store.set_status(1, "u", "retry", now=T0)
    store.mark_all_retries_due()
    assert store.due_retries(T0, timedelta(hours=3)) == [(1, "u")]


def test_saved_is_not_pending_or_due(store):
    store.record_message(1, ["u"]); store.set_status(1, "u", "saved", now=T0)
    assert store.pending() == [] and store.due_retries(T0 + timedelta(days=1), timedelta(hours=3)) == []


def test_find_saved_requires_file_on_disk(store, tmp_path):
    f = tmp_path / "a.wav"; f.write_bytes(b"x")
    store.add_sample(SampleRecord(f, "url", "SC", 1, "a", "cap", 90, "Cmaj", date(2026, 11, 30)))
    assert store.find_saved("SC", 1) == f
    assert store.find_saved("SC", 2) is None
    f.unlink()
    assert store.find_saved("SC", 1) is None


def test_index_csv_appends(store, tmp_path):
    for i in (1, 2):
        store.add_sample(SampleRecord(tmp_path / f"{i}.wav", f"url{i}", f"S{i}", 1, "acc", "cap, with comma",
                                      None, None, date(2026, 11, 30)))
    rows = list(csv.reader(store.index_csv.open()))
    assert rows[0] == ["filename", "url", "account", "caption", "bpm", "key", "saved"]
    assert [r[1] for r in rows[1:]] == ["url1", "url2"]
    assert rows[1][0] == "1.wav" and rows[1][3] == "cap, with comma" and rows[1][6] == "2026-11-30"


def test_reply_id_roundtrip(store):
    store.record_message(1, ["u"]); assert store.reply_id(1) is None
    store.set_reply_id(1, 99); assert store.reply_id(1) == 99


def test_record_message_is_idempotent(store):
    store.record_message(1, ["u"]); store.set_status(1, "u", "saved", now=T0)
    store.record_message(1, ["u"])
    assert store.url_states(1)["u"].status == "saved"


def test_persists_across_instances(store, tmp_path):
    store.record_message(5, ["u"])
    again = Store(store.db_path, store.index_csv)
    assert again.pending() == [(5, "u")]


def test_history_mark_roundtrip(store):
    assert store.history_mark() is None
    store.set_history_mark(42); store.set_history_mark(40)  # never moves backwards
    assert store.history_mark() == 42
