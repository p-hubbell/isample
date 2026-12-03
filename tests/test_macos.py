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
