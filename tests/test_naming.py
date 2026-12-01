from datetime import date

from isample.naming import build_filename, caption_words, key_for_humans

D = date(2026, 11, 30)


def test_full_name():
    assert build_filename(bpm=92, key="Fmin", account="someaccount",
        caption="late night keys 🎹 #beats #producer", saved=D) == \
        "92bpm Fmin - @someaccount - late night keys - 2026-11-30.wav"


def test_missing_parts_are_omitted():
    assert build_filename(bpm=None, key=None, account="a", caption=None, saved=D) == "@a - 2026-11-30.wav"
    assert build_filename(bpm=120, key=None, account="a", caption="", saved=D) == "120bpm - @a - 2026-11-30.wav"
    assert build_filename(bpm=None, key="C#maj", account=None, caption="hi", saved=D) == "C#maj - hi - 2026-11-30.wav"


def test_carousel_suffix():
    assert build_filename(bpm=None, key=None, account="a", caption=None, saved=D,
        position=2, total=3) == "@a - 2026-11-30 (2 of 3).wav"
    assert "(1 of 1)" not in build_filename(bpm=None, key=None, account="a", caption=None, saved=D, position=1, total=1)


def test_hostile_caption_is_safe():
    name = build_filename(bpm=None, key=None, account="../x", caption="../../etc/passwd\nrm -rf /", saved=D)
    assert "/" not in name and "\n" not in name and not name.startswith(".")


def test_emoji_only_caption_and_long_caption():
    assert caption_words("🔥🔥 #fire") == ""
    name = build_filename(bpm=1, key="Cmaj", account="a"*300, caption="word "*500, saved=D)
    assert len(name.removesuffix(".wav")) <= 150
    assert name.startswith("1bpm Cmaj - @") and name.endswith(" - 2026-11-30.wav")


def test_caption_words_drops_mentions_urls_and_limits():
    assert caption_words("@dj check https://x.co/a this out: one two three four five six") == "check this out one two"


def test_key_for_humans():
    assert key_for_humans("Fmin") == "F minor" and key_for_humans("C#maj") == "C# major"
