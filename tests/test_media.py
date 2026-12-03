import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from isample import media
from isample.media import FetchError, classify_error, download_audio, fetch_info, parse_info, resolve_share, to_wav

FIX = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIX / f"{name}.json").read_text())


def done(code=0, out="", err=""):
    return SimpleNamespace(returncode=code, stdout=out, stderr=err)


# --- parse_info
def test_parse_reel():
    info = parse_info(load("reel"))
    assert info.video_items == [1] and info.account == "beatsbycryptic" and info.shortcode == "DejxTcltRBX"
    assert info.caption.startswith("circles") and info.is_playlist is False


def test_parse_mixed_carousel_skips_photos():
    # Real post: photos at 1 and 9 (yt-dlp gives null entries), videos at 2-8.
    info = parse_info(load("carousel"))
    assert info.video_items == [2, 3, 4, 5, 6, 7, 8] and info.account == "veilonme" and info.is_playlist is True


def test_photo_only_and_silent_video_have_no_items():
    assert parse_info({"_type": "playlist", "id": "X", "entries": [None, None]}).video_items == []
    silent = {"id": "Y", "formats": [{"vcodec": "avc1", "acodec": "none"}]}
    assert parse_info(silent).video_items == []


def test_account_fallbacks():
    assert parse_info({"id": "Z", "uploader_id": "123", "formats": [{"acodec": "aac"}]}).account == "123"


# --- classify_error
@pytest.mark.parametrize("stderr,kind", [
    ("ERROR: [Instagram] X: Requested content is not available", "permanent"),
    ("ERROR: [Instagram] X: There is no video in this post", "permanent"),
    ("ERROR: [Instagram] X: HTTP Error 404: Not Found", "permanent"),
    ("ERROR: [Instagram] X: No video formats found!; please report this issue on https://github.com/...", "permanent"),
    ("ERROR: [Instagram] X: login required", "temporary"),
    ("ERROR: [Instagram] X: HTTP Error 429: Too Many Requests", "temporary"),
    ("ERROR: Unable to download webpage: <urlopen error [Errno 8]>", "temporary"),
    ("ERROR: something new and unexpected", "temporary"),
    ("", "temporary"),
])
def test_classify_error(stderr, kind):
    assert classify_error(stderr).kind == kind


def test_error_reason_is_cleaned():
    assert classify_error("WARNING: x\nERROR: [Instagram] ABC: HTTP Error 429: Too Many Requests").reason == \
        "HTTP Error 429: Too Many Requests"
    assert classify_error("ERROR: [Instagram] X: No video formats found!; please report").reason == "no audio in this post"
    assert len(classify_error("ERROR: " + "x" * 500).reason) == 200


# --- fetch_info
def test_fetch_info_uses_json_even_when_some_items_error(monkeypatch):
    out = json.dumps(load("carousel"))
    monkeypatch.setattr(media, "_run", lambda cmd, timeout: done(1, out, "ERROR: [Instagram] a: No video formats found!"))
    assert fetch_info("https://www.instagram.com/p/DGdX9l6s7rZ/", None).video_items == [2, 3, 4, 5, 6, 7, 8]


def test_fetch_info_error_without_json(monkeypatch):
    monkeypatch.setattr(media, "_run", lambda cmd, timeout: done(1, "", "ERROR: [Instagram] X: HTTP Error 429: x"))
    with pytest.raises(FetchError) as e:
        fetch_info("u", None)
    assert e.value.kind == "temporary"


def test_fetch_info_no_videos_is_permanent(monkeypatch):
    monkeypatch.setattr(media, "_run", lambda cmd, timeout: done(0, json.dumps({"id": "X", "entries": [None]})))
    with pytest.raises(FetchError) as e:
        fetch_info("u", None)
    assert (e.value.kind, e.value.reason) == ("permanent", "no audio in this post")


def test_cookies_flag_and_module_invocation(monkeypatch):
    seen = []
    monkeypatch.setattr(media, "_run", lambda cmd, timeout: seen.append(cmd) or done(0, json.dumps(load("reel"))))
    fetch_info("u", "chrome")
    cmd = seen[0]
    assert cmd[1:3] == ["-m", "yt_dlp"] and cmd[cmd.index("--cookies-from-browser") + 1] == "chrome"


# --- download_audio
def test_download_audio_one_call_for_all_items(monkeypatch, tmp_path):
    calls = []

    def fake(cmd, timeout):
        calls.append(cmd)
        for i in (2, 4):
            (tmp_path / f"SC-{i}.m4a").write_bytes(b"a")
        return done(0)

    monkeypatch.setattr(media, "_run", fake)
    got = download_audio("u", "SC", [2, 4], True, tmp_path, None)
    assert got == {2: tmp_path / "SC-2.m4a", 4: tmp_path / "SC-4.m4a"} and len(calls) == 1
    assert calls[0][calls[0].index("--playlist-items") + 1] == "2,4"


def test_download_audio_single_has_no_playlist_flag(monkeypatch, tmp_path):
    def fake(cmd, timeout):
        assert "--playlist-items" not in cmd
        (tmp_path / "SC-1.mp4").write_bytes(b"a")
        return done(0)

    monkeypatch.setattr(media, "_run", fake)
    assert download_audio("u", "SC", [1], False, tmp_path, None) == {1: tmp_path / "SC-1.mp4"}


def test_download_audio_missing_file_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(media, "_run", lambda cmd, timeout: done(1, "", "ERROR: [Instagram] X: HTTP Error 429: x"))
    with pytest.raises(FetchError) as e:
        download_audio("u", "SC", [1], False, tmp_path, None)
    assert e.value.kind == "temporary"


def test_timeout_is_temporary(monkeypatch):
    def boom(cmd, timeout):
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(media, "_run", boom)
    with pytest.raises(FetchError) as e:
        fetch_info("u", None)
    assert e.value.kind == "temporary"


# --- resolve_share
def test_resolve_share_reads_location():
    fetch = lambda url: (302, "https://www.instagram.com/reel/Y/?a=b")
    assert resolve_share("https://www.instagram.com/share/X/", fetch=fetch) == "https://www.instagram.com/reel/Y/?a=b"


def test_resolve_share_relative_location():
    assert resolve_share("https://www.instagram.com/share/X/", fetch=lambda u: (301, "/p/Z/")) == \
        "https://www.instagram.com/p/Z/"


@pytest.mark.parametrize("result", [(200, None), (302, None), OSError("offline")])
def test_resolve_share_failures_are_temporary(result):
    def fetch(url):
        if isinstance(result, Exception):
            raise result
        return result

    with pytest.raises(FetchError) as e:
        resolve_share("https://www.instagram.com/share/X/", fetch=fetch)
    assert e.value.kind == "temporary"


# --- to_wav (real ffmpeg)
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def ffprobe_json(p: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_ffmpeg
def test_to_wav_keeps_rate_and_writes_comment(tmp_path):
    src = tmp_path / "in.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1",
                    "-c:a", "aac", str(src)], check=True)
    to_wav(src, tmp_path / "o.wav", "https://www.instagram.com/reel/X/")
    probe = ffprobe_json(tmp_path / "o.wav")
    s = probe["streams"][0]
    assert s["sample_rate"] == "48000" and s["codec_name"] == "pcm_s24le"
    assert probe["format"]["tags"]["comment"] == "https://www.instagram.com/reel/X/"


@needs_ffmpeg
def test_to_wav_bad_input_is_fetch_error(tmp_path):
    src = tmp_path / "bad.m4a"; src.write_bytes(b"nope")
    with pytest.raises(FetchError):
        to_wav(src, tmp_path / "o.wav", "c")


def test_old_ytdlp_not_available_with_rate_limit_is_temporary():
    e = classify_error("ERROR: [Instagram] X: Requested content is not available, rate-limit reached or login required")
    assert e.kind == "temporary"


# --- subprocess text is UTF-8 everywhere (Windows pipes default to the ANSI code page)
def test_run_round_trips_emoji_captions():
    proc = media._run([sys.executable, "-c", "import sys; print(sys.stdout.encoding.lower(), '⭕️ é')"], 60)
    assert proc.returncode == 0 and proc.stdout.split() == ["utf-8", "⭕️", "é"]


def test_child_kwargs_hide_console_windows_on_windows():
    kw = media.child_kwargs("win32", {"PATH": "x"})
    assert kw["creationflags"] == 0x08000000 and kw["env"]["PYTHONUTF8"] == "1" and kw["env"]["PATH"] == "x"
    assert media.child_kwargs("darwin", {})["creationflags"] == 0
