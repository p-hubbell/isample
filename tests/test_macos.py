import plistlib
from pathlib import Path

from isample.macos import launch_agent_plist, notify_command


def test_notify_passes_text_as_argv_not_script():
    msg = 'saved "x" & do shell script "rm -rf ~"'
    cmd = notify_command("iSample", msg)
    assert cmd[0] == "osascript" and cmd[-1] == msg and cmd[-2] == "iSample"
    assert all("rm -rf" not in part for part in cmd[:-1])


def test_plist():
    d = plistlib.loads(launch_agent_plist("/py", Path("/l.log")))
    assert d["Label"] == "com.isample.worker" and d["KeepAlive"] is True and d["RunAtLoad"] is True
    assert d["ProgramArguments"] == ["/py", "-m", "isample", "run"]
    assert d["StandardOutPath"] == d["StandardErrorPath"] == str(Path("/l.log"))


def test_plist_path_includes_homebrew_for_ffmpeg():
    # launchd agents get /usr/bin:/bin:/usr/sbin:/sbin only; ffmpeg lives in /opt/homebrew/bin.
    d = plistlib.loads(launch_agent_plist("/py", Path("/l.log")))
    assert "/opt/homebrew/bin" in d["EnvironmentVariables"]["PATH"].split(":")


def test_reinstall_waits_for_old_agent_to_unload(monkeypatch, tmp_path):
    # `launchctl bootout` returns before the old agent is gone; bootstrapping then fails with error 5.
    from isample import macos
    calls, state = [], {"prints_until_gone": 2, "bootstrap_failures": 1}

    def fake_run(cmd, **kw):
        calls.append(cmd[1])
        rc = 0
        if cmd[1] == "print":
            rc = 0 if state["prints_until_gone"] > 0 else 113
            state["prints_until_gone"] -= 1
        elif cmd[1] == "bootstrap" and state["bootstrap_failures"]:
            state["bootstrap_failures"] -= 1
            rc = 5
        return type("P", (), {"returncode": rc, "stdout": "", "stderr": "Bootstrap failed: 5"})()

    monkeypatch.setattr(macos.subprocess, "run", fake_run)
    monkeypatch.setattr(macos, "PLIST_PATH", tmp_path / "agent.plist")
    monkeypatch.setattr(macos.time, "sleep", lambda s: None)
    macos.install_agent("/py", tmp_path / "l.log")
    assert calls[0] == "bootout" and calls.count("bootstrap") == 2
    assert calls.index("bootstrap") > max(i for i, c in enumerate(calls) if c == "print")
