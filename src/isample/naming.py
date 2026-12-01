"""Build sample filenames: `{bpm}bpm {key} - @{account} - {caption words} - {date}.wav`."""

from __future__ import annotations

import re
from datetime import date

MAX_STEM = 150
SEP = " - "

_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_TAG = re.compile(r"[#@][\w.]+")
_NON_WORD = re.compile(r"[^\w\s']|_")
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')
_WS = re.compile(r"\s+")


def sanitize(part: str) -> str:
    part = _UNSAFE.sub(" ", part)
    part = _WS.sub(" ", part).strip()
    return part.lstrip(".").strip()


def caption_words(caption: str | None, max_words: int = 5) -> str:
    if not caption:
        return ""
    text = _URL.sub(" ", caption)
    text = _TAG.sub(" ", text)
    text = _NON_WORD.sub(" ", text)
    words = [w for w in (w.strip("'") for w in text.split()) if w]
    return " ".join(words[:max_words])


def _cut_words(text: str, limit: int) -> str:
    """Shorten to at most `limit` chars, at a word boundary when possible."""
    if len(text) <= limit:
        return text
    if limit <= 0:
        return ""
    cut = text[:limit]
    if " " in cut and text[limit] != " ":
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip()


def build_filename(*, bpm: int | None, key: str | None, account: str | None, caption: str | None,
                   saved: date, position: int | None = None, total: int | None = None) -> str:
    head = " ".join(p for p in (f"{bpm}bpm" if bpm is not None else "", sanitize(key or "")) if p)
    acct = sanitize(account or "").lstrip("@").strip()
    words = sanitize(caption_words(caption))
    tail = saved.isoformat()
    suffix = f" ({position} of {total})" if position and total and total > 1 else ""

    def stem(a: str, w: str) -> str:
        parts = [head, f"@{a}" if a else "", w, tail]
        return SEP.join(p for p in parts if p) + suffix

    if len(stem(acct, words)) > MAX_STEM:
        over = len(stem(acct, words)) - MAX_STEM
        words = _cut_words(words, len(words) - over)
        if len(stem(acct, words)) > MAX_STEM:
            over = len(stem(acct, words)) - MAX_STEM
            acct = acct[: max(len(acct) - over, 1)].strip()
    return stem(acct, words) + ".wav"


def key_for_humans(key: str) -> str:
    if key.endswith("maj"):
        return f"{key[:-3]} major"
    if key.endswith("min"):
        return f"{key[:-3]} minor"
    return key
