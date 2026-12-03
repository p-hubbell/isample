"""macOS: notifications and the launchd user agent."""

from __future__ import annotations

import logging
import os
import plistlib
import subprocess
import time
from pathlib import Path

log = logging.getLogger(__name__)

LABEL = "com.isample.worker"
PLIST_PATH = Path(f"~/Library/LaunchAgents/{LABEL}.plist").expanduser()
AGENT_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def notify_command(title: str, message: str) -> list[str]:
    # Text travels as argv items, never spliced into the script, so captions cannot inject AppleScript.
    return ["osascript", "-e", "on run argv",
            "-e", "display notification (item 2 of argv) with title (item 1 of argv)",
            "-e", "end run", "--", title, message]


def notify(title: str, message: str) -> None:
    try:
        subprocess.run(notify_command(title, message), capture_output=True, timeout=10, check=False)
    except Exception:  # a missed notification must never stop the worker
        log.exception("notification failed")


def launch_agent_plist(python: str, log_path: Path) -> bytes:
    return plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [python, "-m", "isample", "run"],
        "RunAtLoad": True,
        "KeepAlive": True,
        "ProcessType": "Background",
        "ThrottleInterval": 30,
        "EnvironmentVariables": {"PATH": AGENT_PATH, "PYTHONUNBUFFERED": "1"},
        "StandardOutPath": str(log_path),
        "StandardErrorPath": str(log_path),
    })


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _loaded() -> bool:
    return subprocess.run(["launchctl", "print", f"{_domain()}/{LABEL}"], capture_output=True).returncode == 0


def install_agent(python: str, log_path: Path) -> str:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["launchctl", "bootout", f"{_domain()}/{LABEL}"], capture_output=True)  # ok if not loaded
    # bootout returns before the old agent is gone, and bootstrapping meanwhile fails with error 5.
    for _ in range(50):
        if not _loaded():
            break
        time.sleep(0.2)
    PLIST_PATH.write_bytes(launch_agent_plist(python, log_path))
    for attempt in range(5):
        proc = subprocess.run(["launchctl", "bootstrap", _domain(), str(PLIST_PATH)],
                              capture_output=True, text=True)
        if proc.returncode == 0:
            return str(PLIST_PATH)
        time.sleep(1)
    raise RuntimeError(f"launchctl bootstrap failed: {proc.stderr.strip()}")


def uninstall_agent() -> None:
    subprocess.run(["launchctl", "bootout", f"{_domain()}/{LABEL}"], capture_output=True)
    PLIST_PATH.unlink(missing_ok=True)
