import logging
import sys
import types
from pathlib import Path

import pytest

from isample import bot as botmod, macos, system, windows
from isample.__main__ import configure_logging
from isample.config import default_dirs


def test_backend_follows_platform():
    assert system.backend("win32") is windows
    assert system.backend("darwin") is macos


def test_mac_dirs():
    home = Path("/Users/ana")
    app, log = default_dirs("darwin", {}, home)
    assert app == home / "Library" / "Application Support" / "isample"
    assert log == home / "Library" / "Logs" / "isample.log"


def test_windows_dirs():
    env = {"APPDATA": r"C:\Users\ana\AppData\Roaming", "LOCALAPPDATA": r"C:\Users\ana\AppData\Local"}
    app, log = default_dirs("win32", env, Path(r"C:\Users\ana"))
    assert app == Path(env["APPDATA"]) / "isample"
    assert log == Path(env["LOCALAPPDATA"]) / "isample" / "isample.log"


def test_windows_dirs_fall_back_to_home_when_env_missing():
    home = Path("/h")
    app, log = default_dirs("win32", {}, home)
    assert app == home / "AppData" / "Roaming" / "isample"
    assert log == home / "AppData" / "Local" / "isample" / "isample.log"


def test_supervise_restarts_after_crash_and_clean_exit():
    runs, sleeps = [], []

    def once():
        runs.append(1)
        if len(runs) == 1:
            raise RuntimeError("boom")
        if len(runs) == 3:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        botmod.supervise(once, sleep=sleeps.append, delay=30)
    assert len(runs) == 3 and sleeps == [30, 30]


def test_log_file_rotates_and_creates_folder(tmp_path):
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        configure_logging(tmp_path / "logs" / "isample.log")
        added = [h for h in root.handlers if h not in before]
        assert len(added) == 1
        from logging.handlers import RotatingFileHandler
        assert isinstance(added[0], RotatingFileHandler) and added[0].maxBytes > 0
        assert (tmp_path / "logs").is_dir()
    finally:
        for h in root.handlers[:]:
            if h not in before:
                root.removeHandler(h); h.close()


def test_delete_token(monkeypatch):
    deleted = []
    fake = types.SimpleNamespace(delete_password=lambda s, a: deleted.append((s, a)))
    monkeypatch.setitem(sys.modules, "keyring", fake)
    system.delete_token()
    assert deleted == [("isample", "discord-bot-token")]
