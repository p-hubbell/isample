"""Real Windows checks: the toast script and the Task Scheduler worker. CI only (ISAMPLE_SYSTEM_TESTS=1):
they register a real logon task and write %APPDATA%\\isample\\config.toml."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from isample import windows

pytestmark = pytest.mark.skipif(sys.platform != "win32" or not os.environ.get("ISAMPLE_SYSTEM_TESTS"),
                                reason="Windows system test; set ISAMPLE_SYSTEM_TESTS=1 on a throwaway machine")


def test_toast_script_runs():
    cmd, extra = windows.notify_command("iSample CI", "toast test ⭕ é")
    proc = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **extra}, timeout=120)
    assert proc.returncode == 0, proc.stderr


def test_task_starts_windowless_worker_that_logs_and_keeps_retrying(tmp_path):
    from isample.config import APP_DIR

    APP_DIR.mkdir(parents=True, exist_ok=True)
    (APP_DIR / "config.toml").write_text((Path(__file__).parents[1] / "config.example.toml").read_text())
    log = tmp_path / "isample.log"
    text = ""
    try:
        windows.install_agent(sys.executable, log)
        assert windows._schtasks("/Query", "/TN", windows.TASK_NAME).returncode == 0
        deadline = time.time() + 120
        while time.time() < deadline and "restarting in" not in text:
            time.sleep(2)
            text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        # No token on the runner: the worker must start under pythonw, log why it stopped, and plan a restart.
        assert "worker stopped; restarting in" in text, text or "(no log written)"
    finally:
        windows.uninstall_agent()
    assert windows._schtasks("/Query", "/TN", windows.TASK_NAME).returncode != 0
    print(text)
