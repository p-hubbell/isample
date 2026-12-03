import base64
import xml.etree.ElementTree as ET
from pathlib import Path

from isample import windows

NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


def _task(xml: str) -> ET.Element:
    return ET.fromstring(xml.encode("utf-16"))


def test_task_runs_worker_at_logon_without_a_time_limit():
    root = _task(windows.task_xml(r"C:\i\.venv\Scripts\pythonw.exe", Path(r"C:\L\isample.log"), r"PC\ana"))
    exe = root.find("t:Actions/t:Exec", NS)
    assert exe.findtext("t:Command", namespaces=NS) == r"C:\i\.venv\Scripts\pythonw.exe"
    args = exe.findtext("t:Arguments", namespaces=NS)
    assert args.startswith("-m isample run --keep-alive --log-file ")
    assert args.endswith('"' + str(Path(r"C:\L\isample.log")) + '"')
    assert root.findtext("t:Triggers/t:LogonTrigger/t:UserId", namespaces=NS) == r"PC\ana"
    p = root.find("t:Principals/t:Principal", NS)
    assert p.findtext("t:LogonType", namespaces=NS) == "InteractiveToken"
    assert p.findtext("t:RunLevel", namespaces=NS) == "LeastPrivilege"
    s = root.find("t:Settings", NS)
    assert s.findtext("t:ExecutionTimeLimit", namespaces=NS) == "PT0S"  # default would kill it after 3 days
    assert s.findtext("t:DisallowStartIfOnBatteries", namespaces=NS) == "false"
    assert s.findtext("t:StopIfGoingOnBatteries", namespaces=NS) == "false"
    assert s.findtext("t:MultipleInstancesPolicy", namespaces=NS) == "IgnoreNew"
    assert s.find("t:RestartOnFailure", NS) is not None


def test_task_xml_escapes_odd_user_and_path():
    root = _task(windows.task_xml(r"C:\R&D <x>\pythonw.exe", Path(r"C:\a&b\l.log"), "PC\\o'<&>"))
    assert root.findtext("t:Actions/t:Exec/t:Command", namespaces=NS) == r"C:\R&D <x>\pythonw.exe"
    assert root.findtext("t:Triggers/t:LogonTrigger/t:UserId", namespaces=NS) == "PC\\o'<&>"


def test_pythonw_preferred_when_present(tmp_path):
    py = tmp_path / "python.exe"; py.write_bytes(b"")
    assert windows.pythonw_for(str(py)) == str(py)  # no pythonw.exe beside it
    (tmp_path / "pythonw.exe").write_bytes(b"")
    assert windows.pythonw_for(str(py)) == str(tmp_path / "pythonw.exe")


def test_notify_keeps_text_out_of_the_script():
    msg = "saved \"x\" '; Remove-Item -Recurse C:\\ #"
    cmd, env = windows.notify_command("iSample", msg)
    assert cmd[0] == "powershell.exe" and "-EncodedCommand" in cmd
    script = base64.b64decode(cmd[cmd.index("-EncodedCommand") + 1]).decode("utf-16-le")
    assert "Remove-Item" not in script and all("Remove-Item" not in c for c in cmd)
    assert env["ISAMPLE_NOTIFY_TITLE"] == "iSample" and env["ISAMPLE_NOTIFY_MESSAGE"] == msg
    assert "$env:ISAMPLE_NOTIFY_MESSAGE" in script


def test_install_registers_and_starts_task(tmp_path, monkeypatch):
    calls = []

    def fake(cmd, **kw):
        calls.append(cmd)
        if "/Create" in cmd:
            xml_path = Path(cmd[cmd.index("/XML") + 1])
            assert _task(xml_path.read_bytes().decode("utf-16")) is not None
        return type("P", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(windows, "_schtasks", lambda *a: fake(["schtasks", *a]))
    monkeypatch.setattr(windows, "current_user", lambda: r"PC\ana")
    where = windows.install_agent(str(tmp_path / "python.exe"), tmp_path / "logs" / "isample.log")
    assert [c[1] for c in calls] == ["/End", "/Create", "/Run"]
    assert calls[1][calls[1].index("/TN") + 1] == windows.TASK_NAME and "/F" in calls[1]
    assert (tmp_path / "logs").is_dir() and windows.TASK_NAME in where


def test_uninstall_ends_and_deletes(monkeypatch):
    calls = []
    monkeypatch.setattr(windows, "_schtasks", lambda *a: calls.append(a))
    windows.uninstall_agent()
    assert [c[0] for c in calls] == ["/End", "/Delete"] and "/F" in calls[1]
