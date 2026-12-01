"""Process one Instagram post: resolve, fetch, download, convert, analyze, name, file, index."""

from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Literal

from . import analysis, media
from .media import FetchError
from .naming import build_filename, key_for_humans
from .store import SampleRecord, Store
from .urls import PostRef, parse_post_url

log = logging.getLogger(__name__)


@dataclass
class UrlResult:
    status: Literal["saved", "retry", "failed"]
    line: str
    files: list[Path] = field(default_factory=list)
    new: list[Path] = field(default_factory=list)  # files written by this call (for notifications)


@dataclass
class Deps:
    resolve_share: Callable = media.resolve_share
    fetch_info: Callable = media.fetch_info
    download_audio: Callable = media.download_audio
    to_wav: Callable = media.to_wav
    estimate_tempo: Callable = analysis.estimate_tempo
    estimate_key: Callable = analysis.estimate_key


def tmp_dir(samples_dir: Path) -> Path:
    return samples_dir / ".isample" / "tmp"


def clean_tmp(samples_dir: Path) -> None:
    tmp = tmp_dir(samples_dir)
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True, exist_ok=True)


def _unique_dest(samples_dir: Path, name: str, shortcode: str) -> Path:
    dest = samples_dir / name
    if not dest.exists():
        return dest
    stem = name.removesuffix(".wav")
    dest = samples_dir / f"{stem} [{shortcode}].wav"
    n = 2
    while dest.exists():
        dest = samples_dir / f"{stem} [{shortcode}] {n}.wav"
        n += 1
    return dest


def _quote(paths: list[Path]) -> str:
    return ", ".join(f'"{p.name}"' for p in paths)


def _line(files: list[Path], new: dict[Path, tuple[int | None, str | None]]) -> str:
    if len(files) == 1 and files[0] in new:
        bpm, key = new[files[0]]
        parts = ([f"{bpm} BPM"] if bpm is not None else []) + ([key_for_humans(key)] if key else [])
        return " · ".join(parts + [f'saved as "{files[0].name}"'])
    if not new:
        return f"already saved as {_quote(files)}"
    return f"saved {len(files)} files: {_quote(files)}"


def process_post(ref: PostRef, *, store: Store, samples_dir: Path, cookies_browser: str | None, today: date,
                 deps: Deps = Deps()) -> UrlResult:
    samples_dir.mkdir(parents=True, exist_ok=True)
    tmp = tmp_dir(samples_dir)
    tmp.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    new: dict[Path, tuple[int | None, str | None]] = {}
    try:
        if ref.kind == "share":
            resolved = deps.resolve_share(ref.url)
            canon = parse_post_url(resolved)
            if canon is None or canon.kind != "post":
                return UrlResult("failed", f"failed: not a post or reel: {resolved}")
            ref = canon

        info = deps.fetch_info(ref.url, cookies_browser)
        total = len(info.video_items)
        by_number: dict[int, Path] = {}
        missing: list[tuple[int, int]] = []  # (video number k, yt-dlp playlist index)
        for k, idx in enumerate(info.video_items, 1):
            hit = store.find_saved(ref.shortcode, k)
            if hit:
                by_number[k] = hit
            else:
                missing.append((k, idx))

        try:
            if missing:
                got = deps.download_audio(ref.url, ref.shortcode, [i for _, i in missing], info.is_playlist,
                                          tmp, cookies_browser)
                for k, idx in missing:
                    wav = tmp / f"{ref.shortcode}-{idx}.wav"
                    deps.to_wav(got[idx], wav, ref.url)
                    bpm, key = deps.estimate_tempo(wav), deps.estimate_key(wav)
                    name = build_filename(bpm=bpm, key=key, account=info.account, caption=info.caption,
                                          saved=today, position=k, total=total)
                    dest = _unique_dest(samples_dir, name, ref.shortcode)
                    os.replace(wav, dest)
                    store.add_sample(SampleRecord(dest, ref.url, ref.shortcode, k, info.account, info.caption,
                                                  bpm, key, today))
                    by_number[k] = dest
                    new[dest] = (bpm, key)
                    saved.append(dest)
        finally:
            for leftover in tmp.glob(f"{ref.shortcode}-*"):
                leftover.unlink(missing_ok=True)

        files = [by_number[k] for k in sorted(by_number)]
        return UrlResult("saved", _line(files, new), files, list(saved))
    except FetchError as e:
        log.info("%s: %s %s", ref.url, e.kind, e.reason)
        if e.kind == "temporary":
            return UrlResult("retry", f"will retry: {e.reason}", list(saved), list(saved))
        return UrlResult("failed", f"failed: {e.reason}", list(saved), list(saved))
