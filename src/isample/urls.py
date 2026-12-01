"""Find Instagram post, reel and share links in free-form message text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

_URL_RE = re.compile(r"(?<![\w.@/])(?:https?://)?(?:www\.|m\.)?instagram\.com/[^\s<>]+", re.IGNORECASE)
_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_TRAILING = ".,;:!?)]}\"'"


@dataclass(frozen=True)
class PostRef:
    url: str
    shortcode: str
    kind: Literal["post", "share"] = "post"


def _find_urls(text: str) -> list[str]:
    return [m.group(0).rstrip(_TRAILING) for m in _URL_RE.finditer(text)]


def _classify(raw: str) -> PostRef | None:
    if "://" not in raw:
        raw = "https://" + raw
    parts = urlsplit(raw)
    host = (parts.hostname or "").lower()
    if host not in ("instagram.com", "www.instagram.com", "m.instagram.com"):
        return None
    segs = [s for s in parts.path.split("/") if s]

    if segs and segs[0] == "share":
        rest = segs[1:]
        if rest and rest[0] in ("reel", "p"):
            rest = rest[1:]
        if len(rest) == 1 and _ID_RE.match(rest[0]):
            return PostRef(f"https://www.instagram.com/share/{rest[0]}/", rest[0], "share")
        return None

    # /<user>/p/<id>/ and /<user>/reel/<id>/ are also used by Instagram.
    if len(segs) == 3 and segs[1] in ("p", "reel"):
        segs = segs[1:]
    if len(segs) != 2 or not _ID_RE.match(segs[1]):
        return None
    kind, code = segs
    if kind == "reels":
        kind = "reel"
    if kind not in ("p", "reel"):
        return None  # includes /reels/audio/<id>/ (len 3) and profile pages
    return PostRef(f"https://www.instagram.com/{kind}/{code}/", code)


def parse_post_url(url: str) -> PostRef | None:
    """Classify a single URL; None if it is not an Instagram post, reel or share link."""
    return _classify(url.strip())


def extract_post_urls(text: str) -> list[PostRef]:
    seen: set[tuple[str, str]] = set()
    out: list[PostRef] = []
    for raw in _find_urls(text):
        ref = _classify(raw)
        if ref is None or (ref.kind, ref.shortcode) in seen:
            continue
        seen.add((ref.kind, ref.shortcode))
        out.append(ref)
    return out


def instagram_links(text: str) -> list[PostRef | str]:
    """Every Instagram link in message order: a PostRef for posts/reels/shares, the raw string otherwise.

    De-duplicated the same way as extract_post_urls (and identical raw strings)."""
    seen: set = set()
    out: list[PostRef | str] = []
    for raw in _find_urls(text):
        ref = _classify(raw)
        k = (ref.kind, ref.shortcode) if ref else raw
        if k not in seen:
            seen.add(k)
            out.append(ref or raw)
    return out


def non_post_instagram_urls(text: str) -> list[str]:
    return [raw for raw in _find_urls(text) if _classify(raw) is None]
