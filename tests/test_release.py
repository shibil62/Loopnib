import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox, QListWidget, QPushButton, QSpinBox
from test_desktop import Desktop as _Base
from test_desktop import QPoint, Qt, QTest, app, load, save, wait_for

import markers
from canvas import PRESETS


class Release(unittest.TestCase):
    setUp = _Base.setUp
    tearDown = _Base.tearDown

    def test_picker(self):
        w = self.w

        def choose():
            dlg = app.activeModalWidget()
            try:
                grid = dlg.findChild(QListWidget)
                self.assertEqual(grid.count(), len(PRESETS))
                dlg.findChild(QComboBox).setCurrentText("Cinema")
                app.processEvents()
                item = grid.item(0)
                QTest.mouseClick(
                    grid.viewport(),
                    Qt.LeftButton,
                    Qt.NoModifier,
                    grid.visualItemRect(item).center(),
                )
                self.assertFalse(item.icon().isNull())
            finally:
                dlg.accept()

        QTimer.singleShot(40, choose)
        w.settings(True)
        self.assertEqual((w.p["w"], w.p["h"]), (2390, 1000))

        def custom():
            dlg = app.activeModalWidget()
            try:
                next(
                    b for b in dlg.findChildren(QPushButton) if b.text() == "Custom"
                ).click()
                for box, n in zip(dlg.findChildren(QSpinBox), [1180, 1350]):
                    box.setValue(n)
                next(
                    b
                    for b in dlg.findChildren(QPushButton)
                    if b.text() == "Swap dimensions"
                ).click()
            finally:
                dlg.accept()

        QTimer.singleShot(40, custom)
        w.settings(False)
        self.assertEqual((w.p["w"], w.p["h"]), (1350, 1180))
        self.assertTrue(all(0 < t[3] <= 8192 and 0 < t[4] <= 8192 for t in PRESETS))

    def test_effect_expansion(self):
        w = self.w
        w.new_kind("Rectangle")
        w.add_effect("Gaussian blur")
        w.add_effect("Exposure")

        def visible():
            return [k for obj, k, _, _ in w.fields if "type" in obj]

        self.assertEqual(visible(), [])
        w.effect_headers[0].click()
        self.assertIn("radius", visible())
        w.effect_headers[1].click()
        self.assertEqual(visible(), ["stops", "gamma"])
        w.effect_headers[1].click()
        self.assertFalse(visible())
        self.assertEqual(len(w.selected()["fx"]), 2)

    def test_markers(self):
        w = self.w
        w.new_kind("Ellipse")
        w.stage.setFocus()
        w.play()
        wait_for(lambda: w.f >= 4)
        QTest.keyClick(w.stage, Qt.Key_M)
        self.assertTrue(w.playing)
        w.stop()
        at = w.p["markers"][0][0]
        self.assertTrue(3 <= at < 50)
        w.seek(54)
        QTest.keyClick(w.stage, Qt.Key_M)
        w.jump_marker(-1)
        self.assertEqual(w.f, at)
        w.jump_marker(1)
        self.assertEqual(w.f, 54)
        w.toggle_marker()
        self.assertEqual(w.p["markers"], [[at, ""]])
        w.history(False)
        self.assertEqual(len(w.p["markers"]), 2)
        w.history(True)
        self.assertEqual(len(w.p["markers"]), 1)
        w.write_markers([[at, "beat"]])
        tl = w.timeline
        x = tl.ox() + at * tl.zoom
        self.assertEqual(markers.near(tl, x)[1], "beat")
        QTest.mouseClick(
            tl.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(round(x), 21)
        )
        self.assertEqual(w.f, at)
        file = self.folder / "test.mforge"
        save(w.p, file)
        self.assertEqual(load(file), w.p)
        save(dict(w.p, markers=[[99, "bad"]]), file)
        with self.assertRaises(ValueError):
            load(file)


del _Base
