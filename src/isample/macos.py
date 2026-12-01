"""Keychain token, notifications and the launchd user agent."""

from __future__ import annotations

import logging
import os
import plistlib
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

KEYCHAIN_SERVICE = "isample"
KEYCHAIN_ACCOUNT = "discord-bot-token"
LABEL = "com.isample.worker"
PLIST_PATH = Path(f"~/Library/LaunchAgents/{LABEL}.plist").expanduser()
AGENT_PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def get_token() -> str:
    import keyring

    token = keyring.get_password(KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT)
    if not token:
        raise RuntimeError("no Discord bot token in the Keychain; run: python -m isample set-token")
    return token


def set_token(token: str) -> None:
    import keyring

    keyring.set_password(KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT, token.strip())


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


def install_agent(python: str, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["launchctl", "bootout", f"{_domain()}/{LABEL}"], capture_output=True)  # ok if not loaded
    PLIST_PATH.write_bytes(launch_agent_plist(python, log_path))
    subprocess.run(["launchctl", "bootstrap", _domain(), str(PLIST_PATH)], check=True)


def uninstall_agent() -> None:
    subprocess.run(["launchctl", "bootout", f"{_domain()}/{LABEL}"], capture_output=True)
    PLIST_PATH.unlink(missing_ok=True)
