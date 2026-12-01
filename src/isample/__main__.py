"""python -m isample run | set-token | install-agent | uninstall-agent"""

from __future__ import annotations

import argparse
import getpass
import logging
import sys

from . import macos
from .config import LOG_PATH, load_config


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="isample")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="run the worker in the foreground (launchd uses this)")
    sub.add_parser("set-token", help="store the Discord bot token in the macOS Keychain")
    sub.add_parser("install-agent", help="install and start the launchd user agent")
    sub.add_parser("uninstall-agent", help="stop and remove the launchd user agent")
    args = ap.parse_args(argv)

    if args.cmd == "set-token":
        token = getpass.getpass("Discord bot token (input hidden): ")
        if not token.strip():
            print("no token entered", file=sys.stderr)
            return 1
        macos.set_token(token)
        print("saved to Keychain")
        return 0
    if args.cmd == "install-agent":
        load_config()  # fail now, not inside launchd, if the config is missing
        macos.install_agent(sys.executable, LOG_PATH)
        print(f"installed {macos.PLIST_PATH}; logs: {LOG_PATH}")
        return 0
    if args.cmd == "uninstall-agent":
        macos.uninstall_agent()
        print("uninstalled")
        return 0

    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("discord").setLevel(logging.WARNING)
    from .bot import run

    run(load_config())
    return 0


if __name__ == "__main__":
    sys.exit(main())
