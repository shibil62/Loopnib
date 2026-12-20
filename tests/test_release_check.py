"""Exercise the Qt request, prompt and link without contacting a public repo."""

import json
import unittest
from unittest.mock import patch

import test_desktop as ui
from PySide6.QtCore import QObject, QSettings, QTimer, Signal
from PySide6.QtWidgets import QMessageBox
from updates import Updates, newer


class Response(QObject):
    finished = Signal()

    def readAll(self):
        return json.dumps(
            dict(tag_name="v1.1.0", prerelease=False, draft=False)
        ).encode()


class ReleaseCheck(unittest.TestCase):
    setUp = ui.Desktop.setUp
    tearDown = ui.Desktop.tearDown

    def test_request_and_popup(self):
        updater = Updates(self.w)
        updater.settings = QSettings(
            str(self.folder / "check.ini"), QSettings.IniFormat
        )
        reply = Response(updater)

        def click():
            box = ui.app.activeModalWidget()
            if box:
                box.reject() if not isinstance(box, QMessageBox) else next(
                    b for b in box.buttons() if b.text() == "View release"
                ).click()

        with (
            patch.object(updater.net, "get", return_value=reply) as request,
            patch("updates.QDesktopServices.openUrl") as visit,
        ):
            updater.check()
            self.assertEqual(
                request.call_args.args[0].url().toString(),
                "https://api.github.com/repos/shibil62/Loopnib/releases/latest",
            )
            QTimer.singleShot(40, click)
            self.w.busy = False
            reply.finished.emit()
            self.assertEqual(
                visit.call_args.args[0].toString(),
                "https://github.com/shibil62/Loopnib/releases/tag/v1.1.0",
            )
            updater.check()
            self.assertEqual(request.call_count, 1)
            request.return_value = Response(updater)
            updater.check(True)
            self.assertEqual(request.call_count, 2)

    def test_release_policy(self):
        data = dict(tag_name="v1.0.0", draft=False, prerelease=False)
        self.assertEqual(newer(data), "")
        for change in (
            dict(tag_name="v0.8.1"),
            dict(tag_name="v2.0.0", draft=True),
            dict(tag_name="v2.0.0", prerelease=True),
            dict(tag_name="v1.1.0/other"),
        ):
            self.assertFalse(newer(dict(data, **change)))
