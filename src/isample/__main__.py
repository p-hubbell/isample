"""python -m isample run | set-token | delete-token | install-agent | uninstall-agent"""

from __future__ import annotations

import argparse
import getpass
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from . import system
from .config import LOG_PATH, load_config

log = logging.getLogger("isample")

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configure_logging(log_file: Path | None) -> None:
    """Log to stderr (launchd and terminals capture it) or, for the windowless Windows worker, to a
    rotating file: pythonw has no stderr at all."""
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3,
                                                       encoding="utf-8")
    else:
        handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("discord").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="isample")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run_p = sub.add_parser("run", help="run the worker in the foreground (the background agent uses this)")
    run_p.add_argument("--log-file", type=Path, help="log to this file (rotated) instead of the terminal")
    run_p.add_argument("--keep-alive", action="store_true", help="restart the worker if it stops")
    sub.add_parser("set-token", help="save the Discord bot token (Keychain / Credential Manager)")
    sub.add_parser("delete-token", help="remove the saved Discord bot token")
    sub.add_parser("install-agent", help="start the worker in the background now and at every login")
    sub.add_parser("uninstall-agent", help="stop the background worker and remove it from login")
    args = ap.parse_args(argv)

    if args.cmd == "set-token":
        token = getpass.getpass("Discord bot token (input hidden): ")
        if not token.strip():
            print("no token entered", file=sys.stderr)
            return 1
        system.set_token(token)
        print("token saved")
        return 0
    if args.cmd == "delete-token":
        try:
            system.delete_token()
        except Exception as e:  # keyring raises PasswordDeleteError when there is none
            print(f"no token removed: {e}", file=sys.stderr)
            return 1
        print("token removed")
        return 0
    if args.cmd == "install-agent":
        load_config()  # fail now, in the terminal, rather than silently in the background
        where = system.install_agent(sys.executable, LOG_PATH)
        print(f"installed {where}; logs: {LOG_PATH}")
        return 0
    if args.cmd == "uninstall-agent":
        system.uninstall_agent()
        print("uninstalled")
        return 0

    configure_logging(args.log_file)
    from .bot import run

    try:
        run(load_config(), keep_alive=args.keep_alive)
    except Exception:  # in the background this log is the only place an error shows up
        log.exception("iSample could not start")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
