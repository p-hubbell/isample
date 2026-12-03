"""yt-dlp and ffmpeg wrappers, plus resolving Instagram share links."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal
from urllib.parse import urljoin

INFO_TIMEOUT = 120
DOWNLOAD_TIMEOUT = 600
CONVERT_TIMEOUT = 600
UPDATE_TIMEOUT = 300
NO_AUDIO = "no audio in this post"
# A full browser UA gets a 200 HTML page with no post link; a plain UA gets the 302 (checked 2026-11-30).
USER_AGENT = "Mozilla/5.0"

_PERMANENT = (
    "requested content is not available",
    "http error 404",
    "http error 410",
)
_NO_AUDIO = ("there is no video in this post", "no video formats found")
_PREFIX = re.compile(r"^ERROR:\s*(\[[^\]]+\]\s*[^:\s]+:\s*)?")


@dataclass
class FetchError(Exception):
    kind: Literal["permanent", "temporary"]
    reason: str

    def __post_init__(self) -> None:
        super().__init__(f"{self.kind}: {self.reason}")


@dataclass
class PostInfo:
    shortcode: str
    account: str | None
    caption: str | None
    video_items: list[int] = field(default_factory=list)
    is_playlist: bool = False  # carousel: download with --playlist-items


def _has_audio(entry: dict) -> bool:
    # acodec "none" = known video-only; None = unknown (progressive formats usually carry audio).
    return any(f.get("acodec") != "none" for f in entry.get("formats") or [])


def parse_info(info: dict) -> PostInfo:
    account = next((info[k] for k in ("channel", "uploader_id", "uploader") if info.get(k)), None)
    if "entries" in info:
        items = [i for i, e in enumerate(info["entries"] or [], 1) if e and _has_audio(e)]
    else:
        items = [1] if _has_audio(info) else []
    return PostInfo(info.get("id") or "", account, info.get("description") or None, items, "entries" in info)


def classify_error(stderr: str) -> FetchError:
    lines = [ln for ln in stderr.splitlines() if ln.startswith("ERROR:")]
    last = lines[-1] if lines else (stderr.strip().splitlines() or ["unknown error"])[-1]
    low = last.lower()
    if any(p in low for p in _NO_AUDIO):
        return FetchError("permanent", NO_AUDIO)
    reason = _PREFIX.sub("", last).split("; please report", 1)[0].strip()[:200] or "unknown error"
    transient = any(t in low for t in ("rate-limit", "rate limit", "login required", "429"))
    kind = "permanent" if any(p in low for p in _PERMANENT) and not transient else "temporary"
    return FetchError(kind, reason)


CREATE_NO_WINDOW = 0x08000000  # subprocess.CREATE_NO_WINDOW, which only exists on Windows


def child_kwargs(platform: str = sys.platform, environ: dict | None = None) -> dict:
    """UTF-8 text in both directions (captions carry emoji; Windows pipes default to the ANSI code page),
    and no console window flashing up for each yt-dlp/ffmpeg run under the windowless pythonw."""
    env = dict(os.environ if environ is None else environ)
    env["PYTHONUTF8"] = "1"
    return {"env": env, "creationflags": CREATE_NO_WINDOW if platform == "win32" else 0}


def _run(cmd: list[str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, stdin=subprocess.DEVNULL, **child_kwargs())


def _ytdlp(args: list[str], cookies_browser: str | None, timeout: float) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings"]
    if cookies_browser:
        cmd += ["--cookies-from-browser", cookies_browser]
    try:
        return _run(cmd + args, timeout)
    except subprocess.TimeoutExpired:
        raise FetchError("temporary", f"yt-dlp timed out after {int(timeout)} s") from None


def fetch_info(post_url: str, cookies_browser: str | None) -> PostInfo:
    proc = _ytdlp(["-J", post_url], cookies_browser, INFO_TIMEOUT)
    # yt-dlp exits non-zero when some carousel items are photos but still prints the post's JSON.
    try:
        data = json.loads(proc.stdout) if proc.stdout.strip() else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        raise classify_error(proc.stderr)
    info = parse_info(data)
    if not info.video_items:
        raise FetchError("permanent", NO_AUDIO)
    return info


def download_audio(post_url: str, shortcode: str, items: list[int], is_playlist: bool, dest_dir: Path,
                   cookies_browser: str | None) -> dict[int, Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    args = ["-f", "bestaudio/best", "-o", str(dest_dir / f"{shortcode}-%(playlist_index|1)s.%(ext)s")]
    if is_playlist:
        args += ["--playlist-items", ",".join(map(str, items))]
    proc = _ytdlp(args + [post_url], cookies_browser, DOWNLOAD_TIMEOUT)
    found: dict[int, Path] = {}
    for i in items:
        hits = [p for p in dest_dir.glob(f"{shortcode}-{i}.*") if p.suffix not in (".part", ".ytdl")]
        if hits:
            found[i] = hits[0]
    if len(found) < len(items):
        err = classify_error(proc.stderr)
        if proc.returncode == 0 and not proc.stderr.strip():
            err = FetchError("temporary", "download produced no file")
        raise err
    return found


def to_wav(src: Path, dest: Path, comment: str) -> None:
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vn", "-map_metadata", "-1",
           "-c:a", "pcm_s24le", "-metadata", f"comment={comment}", str(dest)]
    try:
        proc = _run(cmd, CONVERT_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise FetchError("temporary", "audio conversion timed out") from None
    if proc.returncode != 0:
        msg = (proc.stderr.strip().splitlines() or ["ffmpeg failed"])[-1][:200]
        raise FetchError("temporary", f"audio conversion failed: {msg}")


def _head(url: str) -> tuple[int, str | None]:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):  # noqa: ANN002
            return None

    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(req, timeout=15) as resp:
            return resp.status, resp.headers.get("Location")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location")


def resolve_share(share_url: str, fetch: Callable[[str], tuple[int, str | None]] = _head) -> str:
    try:
        status, location = fetch(share_url)
    except OSError as e:
        raise FetchError("temporary", f"could not open share link: {e}") from None
    if 300 <= status < 400 and location:
        return urljoin(share_url, location)
    raise FetchError("temporary", f"share link did not redirect (HTTP {status})")


def update_ytdlp() -> bool:
    try:
        proc = _run([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp"], UPDATE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0
