"""Check public GitHub releases without downloading or executing files."""

import json
import re
import time

from PySide6.QtCore import QObject, QSettings, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import QMessageBox

VERSION = "1.0.0"
REPO = "shibil62/Loopnib"


def newer(data):
    if (
        not isinstance(data, dict)
        or data.get("draft", True)
        or data.get("prerelease", True)
    ):
        return None
    tag = data.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(
        r"v?[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", tag
    ):
        return None
    return (
        tag
        if tuple(map(int, tag.lstrip("v").split(".")))
        > tuple(map(int, VERSION.split(".")))
        else ""
    )


class Updates(QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.settings = QSettings("Loopnib", "Updates")
        self.net = QNetworkAccessManager(self)
        self.busy = False

    def enabled(self):
        return self.settings.value("enabled", True, type=bool)

    def check(self, manual=False):
        now = int(time.time())
        if self.busy or (
            not manual
            and (
                not self.enabled()
                or now - self.settings.value("last", 0, type=int) < 86400
            )
        ):
            return
        self.settings.setValue("last", now)
        req = QNetworkRequest(
            QUrl(f"https://api.github.com/repos/{REPO}/releases/latest")
        )
        req.setRawHeader(b"User-Agent", b"Loopnib-Update")
        req.setTransferTimeout(8000)
        self.busy = True
        reply = self.net.get(req)

        def finish():
            self.busy = False
            try:
                tag = newer(json.loads(bytes(reply.readAll())))
            except (ValueError, RecursionError):
                tag = None
            finally:
                reply.deleteLater()
            self.show_result(tag, manual)

        reply.finished.connect(finish)

    def show_result(self, tag, manual):
        win = self.parent()
        if win.closing or (not manual and not self.enabled()):
            return
        if not tag:
            if manual:
                QMessageBox.information(
                    win,
                    "Loopnib updates",
                    "You're up to date."
                    if tag == ""
                    else "No stable release available or GitHub could not be reached.",
                )
            return
        if not manual:
            if tag == self.settings.value("skip"):
                return
            if win.playing or win.working or win.busy:
                QTimer.singleShot(3000, self, lambda: self.show_result(tag, False))
                return
        box = QMessageBox(win)
        box.setWindowTitle("Loopnib update")
        box.setText(f"Loopnib {tag} is available. You have {VERSION}.")
        visit = box.addButton("View release", QMessageBox.AcceptRole)
        box.addButton("Later", QMessageBox.RejectRole)
        if not manual:
            skip = box.addButton("Skip this version", QMessageBox.ActionRole)
        box.exec()
        if box.clickedButton() == visit:
            QDesktopServices.openUrl(
                QUrl(f"https://github.com/{REPO}/releases/tag/{tag}")
            )
        elif not manual and box.clickedButton() == skip:
            self.settings.setValue("skip", tag)
        box.deleteLater()
