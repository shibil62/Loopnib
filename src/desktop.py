"""Optional Windows integration, plus single-instance project handoff."""

import os
import uuid
from pathlib import Path

from PySide6.QtCore import QFile, QFileSystemWatcher, QLockFile, QStandardPaths

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "Loopnib.exe"
PROGID = "Loopnib.Project.1"


def register_windows():
    import ctypes
    import winreg as reg

    if not EXE.is_file():
        raise FileNotFoundError(str(EXE))

    def setkey(path, value, name=""):
        with reg.CreateKeyEx(
            reg.HKEY_CURRENT_USER, "Software\\Classes\\" + path, 0, reg.KEY_SET_VALUE
        ) as key:
            reg.SetValueEx(key, name, 0, reg.REG_SZ, value)

    setkey(PROGID, "Loopnib project")
    setkey(PROGID + r"\DefaultIcon", f'"{EXE}",0')
    setkey(PROGID + r"\shell\open\command", f'"{EXE}" "%1"')
    setkey(r"Applications\Loopnib.exe\shell\open\command", f'"{EXE}" "%1"')
    setkey(r"Applications\Loopnib.exe\SupportedTypes", "", ".mforge")
    setkey(r".mforge\OpenWithProgids", "", PROGID)
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, r"Software\Classes\.mforge") as key:
            existing = reg.QueryValueEx(key, "")[0]
    except FileNotFoundError:
        existing = ""
    if not existing or existing == PROGID:
        setkey(".mforge", PROGID)
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    desktop = Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
    link = desktop / "Loopnib.lnk"
    if link.exists() and Path(QFile.symLinkTarget(str(link))) != EXE:
        link = desktop / "Loopnib 1.0.0.lnk"
    if not link.exists() and not QFile.link(str(EXE), str(link)):
        raise OSError(
            "Project type registered. Windows could not create a shortcut on this desktop."
        )
    return "Desktop shortcut ready. Double-click a .mforge project. If Windows asks, choose Loopnib and select Always."


def setup(parent):
    from PySide6.QtWidgets import QMessageBox

    try:
        message = register_windows()
    except Exception as e:
        QMessageBox.warning(parent, "Windows setup", str(e))
    else:
        QMessageBox.information(parent, "Windows setup", message)


class ProjectInbox:
    """One lock per user. Watch only the private request directory, with no polling."""

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = QLockFile(str(self.root / "editor.lock"))
        self.lock.setStaleLockTime(0)
        self.watcher = None
        self.reading = False

    def close(self):
        if self.watcher:
            self.watcher.blockSignals(True)
            self.watcher.deleteLater()
        self.lock.unlock()


def instance(project="", name=None):
    inbox = ProjectInbox(name or Path.home() / ".motionforge" / "inbox")
    if inbox.lock.tryLock(0):
        for item in inbox.root.glob("*.request"):
            item.unlink(missing_ok=True)
        return inbox
    if inbox.lock.error() != QLockFile.LockFailedError:
        raise RuntimeError("Could not access the Loopnib settings folder.")
    tmp = inbox.root / (uuid.uuid4().hex + ".tmp")
    tmp.write_text(project, encoding="utf8")
    os.replace(tmp, tmp.with_suffix(".request"))
    return None


def receive(server, window):
    def accept(*args):
        if server.reading:
            return
        server.reading = True
        try:
            for item in sorted(server.root.glob("*.request")):
                try:
                    path = item.read_text(encoding="utf8")
                    item.unlink()
                except (OSError, UnicodeError):
                    continue
                if window.isMinimized():
                    window.showNormal()
                window.raise_()
                window.activateWindow()
                if path.lower().endswith(".mforge") and Path(path).is_file():
                    window.open_file(path)
        finally:
            server.reading = False

    server.watcher = QFileSystemWatcher([str(server.root)])
    server.watcher.directoryChanged.connect(accept)
    accept()
