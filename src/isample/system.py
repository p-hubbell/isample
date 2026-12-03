"""The one place that picks macOS or Windows: token storage, notifications and the background agent."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

from . import macos, windows

TOKEN_SERVICE = "isample"
TOKEN_ACCOUNT = "discord-bot-token"


def backend(platform: str = sys.platform) -> ModuleType:
    return windows if platform == "win32" else macos


# keyring stores this in the macOS Keychain or the Windows Credential Manager.
def get_token() -> str:
    import keyring

    token = keyring.get_password(TOKEN_SERVICE, TOKEN_ACCOUNT)
    if not token:
        raise RuntimeError("no Discord bot token saved; run: python -m isample set-token")
    return token


def set_token(token: str) -> None:
    import keyring

    keyring.set_password(TOKEN_SERVICE, TOKEN_ACCOUNT, token.strip())


def delete_token() -> None:
    import keyring

    keyring.delete_password(TOKEN_SERVICE, TOKEN_ACCOUNT)


def notify(title: str, message: str) -> None:
    backend().notify(title, message)


def install_agent(python: str, log_path: Path) -> str:
    return backend().install_agent(python, log_path)


def uninstall_agent() -> None:
    backend().uninstall_agent()
