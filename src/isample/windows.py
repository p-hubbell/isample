"""Windows: toast notifications and a Task Scheduler task that runs the worker at logon."""

from __future__ import annotations

import base64
import logging
import os
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from .media import child_kwargs

log = logging.getLogger(__name__)

TASK_NAME = "iSample"
# Windows PowerShell's own AppUserModelID: toasts need a registered app id, and this one always is.
TOAST_APP_ID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"

# The text arrives in environment variables, never inside the script, so captions cannot inject PowerShell.
_TOAST_SCRIPT = f"""
$ErrorActionPreference = 'Stop'
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(
    [Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$text = $xml.GetElementsByTagName('text')
[void]$text.Item(0).AppendChild($xml.CreateTextNode($env:ISAMPLE_NOTIFY_TITLE))
[void]$text.Item(1).AppendChild($xml.CreateTextNode($env:ISAMPLE_NOTIFY_MESSAGE))
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{TOAST_APP_ID}').Show($toast)
"""


def notify_command(title: str, message: str) -> tuple[list[str], dict[str, str]]:
    encoded = base64.b64encode(_TOAST_SCRIPT.encode("utf-16-le")).decode("ascii")
    cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-EncodedCommand", encoded]
    return cmd, {"ISAMPLE_NOTIFY_TITLE": title, "ISAMPLE_NOTIFY_MESSAGE": message}


def notify(title: str, message: str) -> None:
    cmd, extra = notify_command(title, message)
    kw = child_kwargs()
    kw["env"].update(extra)
    try:
        subprocess.run(cmd, capture_output=True, timeout=30, check=False, stdin=subprocess.DEVNULL, **kw)
    except Exception:  # a missed notification must never stop the worker
        log.exception("notification failed")


def pythonw_for(python: str) -> str:
    """The console-less interpreter beside `python`, so the background worker opens no window."""
    w = Path(python).with_name("pythonw.exe")
    return str(w) if w.exists() else python


def current_user() -> str:
    user = os.environ.get("USERNAME")
    domain = os.environ.get("USERDOMAIN")
    if user:
        return f"{domain}\\{user}" if domain else user
    return subprocess.run(["whoami"], capture_output=True, text=True, check=True).stdout.strip()


def task_xml(pythonw: str, log_path: Path, user: str) -> str:
    args = f'-m isample run --keep-alive --log-file "{log_path}"'
    e = escape
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>iSample: turns Instagram links shared to Discord into WAV samples.</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{e(user)}</UserId>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{e(user)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>999</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{e(pythonw)}</Command>
      <Arguments>{e(args)}</Arguments>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          **child_kwargs())


def install_agent(python: str, log_path: Path) -> str:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    _schtasks("/End", "/TN", TASK_NAME)  # restart if already running; fails harmlessly if not
    fd, xml_path = tempfile.mkstemp(suffix=".xml")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(task_xml(pythonw_for(python), log_path, current_user()).encode("utf-16"))
        proc = _schtasks("/Create", "/TN", TASK_NAME, "/XML", xml_path, "/F")
        if proc.returncode != 0:
            raise RuntimeError(f"schtasks /Create failed: {(proc.stderr or proc.stdout).strip()}")
    finally:
        os.unlink(xml_path)
    proc = _schtasks("/Run", "/TN", TASK_NAME)
    if proc.returncode != 0:
        raise RuntimeError(f"schtasks /Run failed: {(proc.stderr or proc.stdout).strip()}")
    return f"Task Scheduler task '{TASK_NAME}'"


def uninstall_agent() -> None:
    _schtasks("/End", "/TN", TASK_NAME)
    _schtasks("/Delete", "/TN", TASK_NAME, "/F")
