import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pytest

from isample.media import FetchError, PostInfo
from isample.pipeline import Deps, clean_tmp, process_post
from isample.store import Store
from isample.urls import PostRef

D = date(2026, 11, 30)
REF = PostRef("https://www.instagram.com/reel/A111/", "A111")
REF_B = PostRef("https://www.instagram.com/reel/B222/", "B222")
NAME = "92bpm Fmin - @acc - late night keys - 2026-11-30.wav"


@dataclass
class Env:
    samples_dir: Path
    store: Store
    info: dict = field(default_factory=dict)  # shortcode -> PostInfo
    downloads: int = 0
    download_items: list = field(default_factory=list)
    conversions: list = field(default_factory=list)
    resolved: dict = field(default_factory=dict)
    tempo: int | None = 92
    key: str | None = "Fmin"
    fail_fetch: FetchError | None = None
    fail_convert_at: int | None = None  # playlist index whose conversion raises

    def fetch_info(self, url, cookies):
        if self.fail_fetch:
            raise self.fail_fetch
        sc = url.rstrip("/").rsplit("/", 1)[1]
        return self.info.get(sc) or PostInfo(sc, "acc", "late night keys #beats", [1], False)

    def download_audio(self, url, shortcode, items, is_playlist, dest_dir, cookies):
        self.downloads += 1
        self.download_items.append(list(items))
        dest_dir.mkdir(parents=True, exist_ok=True)
        out = {}
        for i in items:
            p = dest_dir / f"{shortcode}-{i}.m4a"
            p.write_bytes(b"audio")
            out[i] = p
        return out

    def to_wav(self, src, dest, comment):
        idx = int(src.stem.rsplit("-", 1)[1])
        dest.write_bytes(b"RIFF-half")
        if self.fail_convert_at == idx:
            raise FetchError("temporary", "audio conversion failed: boom")
        if self.fail_convert_at == -1:
            raise RuntimeError("crash mid conversion")
        self.conversions.append(comment)

    def resolve_share(self, url):
        return self.resolved[url]

    @property
    def kwargs(self):
        deps = Deps(resolve_share=self.resolve_share, fetch_info=self.fetch_info,
                    download_audio=self.download_audio, to_wav=self.to_wav,
                    estimate_tempo=lambda p: self.tempo, estimate_key=lambda p: self.key)
        return dict(store=self.store, samples_dir=self.samples_dir, cookies_browser=None, today=D, deps=deps)


@pytest.fixture
def env(tmp_path):
    samples = tmp_path / "iSample"
    return Env(samples, Store(tmp_path / "state.sqlite", samples / ".isample" / "index.csv"))


def wavs(env):
    return sorted(p.name for p in env.samples_dir.glob("*.wav"))


def test_saves_and_names(env):
    r = process_post(REF, **env.kwargs)
    assert r.status == "saved" and r.line == f'92 BPM · F minor · saved as "{NAME}"'
    assert (env.samples_dir / NAME).exists() and r.files == [env.samples_dir / NAME]
    assert env.conversions == [REF.url]
    assert list((env.samples_dir / ".isample" / "tmp").iterdir()) == []


def test_line_omits_missing_estimates(env):
    env.tempo, env.key = None, None
    r = process_post(REF, **env.kwargs)
    assert r.line == 'saved as "@acc - late night keys - 2026-11-30.wav"'


def test_duplicate_returns_existing(env):
    process_post(REF, **env.kwargs)
    r = process_post(REF, **env.kwargs)
    assert r.status == "saved" and r.line == f'already saved as "{NAME}"' and env.downloads == 1


def test_redownloads_if_file_deleted(env):
    process_post(REF, **env.kwargs)
    (env.samples_dir / NAME).unlink()
    r = process_post(REF, **env.kwargs)
    assert env.downloads == 2 and r.line.endswith(f'saved as "{NAME}"') and (env.samples_dir / NAME).exists()


def test_name_collision_does_not_overwrite(env):
    a = process_post(REF, **env.kwargs).files[0]
    a.write_bytes(b"original")
    b = process_post(REF_B, **env.kwargs).files[0]
    assert a != b and b.name.endswith(" [B222].wav") and a.read_bytes() == b"original"


def test_failure_mid_conversion_leaves_no_partial(env):
    env.fail_convert_at = -1
    with pytest.raises(RuntimeError):
        process_post(REF, **env.kwargs)
    assert wavs(env) == []


@pytest.mark.parametrize("kind,status,prefix", [("temporary", "retry", "will retry: "), ("permanent", "failed", "failed: ")])
def test_temporary_and_permanent_errors(env, kind, status, prefix):
    env.fail_fetch = FetchError(kind, "nope")
    r = process_post(REF, **env.kwargs)
    assert (r.status, r.line, r.files) == (status, prefix + "nope", [])


def test_carousel_two_videos(env):
    env.info["A111"] = PostInfo("A111", "acc", "keys", [1, 2], True)
    r = process_post(REF, **env.kwargs)
    assert [f.name for f in r.files] == ["92bpm Fmin - @acc - keys - 2026-11-30 (1 of 2).wav",
                                         "92bpm Fmin - @acc - keys - 2026-11-30 (2 of 2).wav"]
    assert r.line == 'saved 2 files: "' + r.files[0].name + '", "' + r.files[1].name + '"'
    assert env.downloads == 1


def test_carousel_numbers_by_video(env):
    env.info["A111"] = PostInfo("A111", "acc", "keys", [2, 4], True)
    r = process_post(REF, **env.kwargs)
    assert env.download_items == [[2, 4]]
    assert [f.name[-12:] for f in r.files] == ["(1 of 2).wav", "(2 of 2).wav"]
    assert env.store.find_saved("A111", 2) == r.files[1]


def test_carousel_partial_reuse_downloads_only_missing(env):
    env.info["A111"] = PostInfo("A111", "acc", "keys", [2, 4], True)
    first = process_post(REF, **env.kwargs).files
    first[1].unlink()
    r = process_post(REF, **env.kwargs)
    assert env.download_items[-1] == [4] and r.line.startswith("saved 2 files")


def test_carousel_later_item_failure_keeps_earlier(env):
    env.info["A111"] = PostInfo("A111", "acc", "keys", [1, 2], True)
    env.fail_convert_at = 2
    r = process_post(REF, **env.kwargs)
    assert r.status == "retry" and r.line == "will retry: audio conversion failed: boom"
    assert len(r.files) == 1 and r.files[0].exists()
    assert wavs(env) == [r.files[0].name]


def test_share_link_resolved(env):
    share = PostRef("https://www.instagram.com/share/S1/", "S1", "share")
    env.resolved[share.url] = "https://www.instagram.com/reel/A111/?utm_source=ig_web_copy_link"
    r = process_post(share, **env.kwargs)
    assert r.status == "saved" and env.conversions == [REF.url]
    assert env.store.find_saved("A111", 1) == r.files[0]


def test_share_resolving_to_profile_fails(env):
    share = PostRef("https://www.instagram.com/share/S2/", "S2", "share")
    env.resolved[share.url] = "https://www.instagram.com/someacct/"
    r = process_post(share, **env.kwargs)
    assert r.status == "failed" and r.line == "failed: not a post or reel: https://www.instagram.com/someacct/"


def test_clean_tmp(env):
    tmp = env.samples_dir / ".isample" / "tmp"
    tmp.mkdir(parents=True)
    (tmp / "junk.part").write_bytes(b"x")
    clean_tmp(env.samples_dir)
    assert tmp.is_dir() and list(tmp.iterdir()) == []
