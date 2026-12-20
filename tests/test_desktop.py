"""Exercise the preview and timeline through real mouse events."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import desktop
import main
from icons import PATHS, icon
from model import layer, load, project, save
from output import export

app = QApplication.instance() or QApplication([])
L = Qt.LeftButton
N = Qt.NoModifier


def wait_for(check):
    deadline = time.monotonic() + 5
    while not check() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert check()


def drag(widget, p, q, double=False):
    first = QTest.mouseDClick if double else QTest.mousePress
    first(widget, L, N, p)
    QTest.mouseMove(widget, q)
    QTest.mouseRelease(widget, L, N, q)


class Desktop(unittest.TestCase):
    def setUp(self):
        self.hook = sys.excepthook
        self.errors = []
        sys.excepthook = lambda kind, e, tb: self.errors.append(e)
        self.tmp = tempfile.TemporaryDirectory()
        # Windows TEMP can use a short alias. Match the resolved paths used by media.inspect.
        self.folder = Path(self.tmp.name).resolve()
        self.old = main.RECOVERY
        main.RECOVERY = self.folder / "recovery.mforge"
        self.w = main.Editor(project(320, 180, 24, 60))
        self.w.show()
        app.processEvents()

    def tearDown(self):
        self.w.dirty = False
        self.w.close()
        app.processEvents()
        sys.excepthook = self.hook
        main.RECOVERY = self.old
        self.tmp.cleanup()
        self.assertFalse(self.errors, str(self.errors))

    def import_three(self):
        files = []
        for i, color in enumerate(["#cccccc", "#555555"]):
            src = QImage(100, 100, QImage.Format_ARGB32)
            src.fill(QColor(color))
            path = self.folder / f"my image {i}.png"
            self.assertTrue(src.save(str(path)))
            files.append(str(path))
        p = project(320, 180, 24, 24)
        p["layers"] = [layer("Ellipse", p)]
        movie = self.folder / "my clip.mp4"
        export(p, movie)
        self.w.add_media([*files, str(movie)])
        wait_for(lambda: not self.w.busy)
        self.assertEqual(len(self.w.thumbs), 3)
        self.assertEqual(
            [d["kind"] for d in self.w.p["layers"]], ["Image", "Image", "Video"]
        )

    def test_two_photos_video(self):
        self.import_three()
        w = self.w
        stage = w.stage
        r, s = stage.box()
        c = r.center().toPoint()
        corner = stage.geometry_for(w.selected())[1][0].toPoint()
        drag(stage, corner, (c + corner) / 2)
        delta = QPoint(round(141 * s), 0)
        drag(stage, c, c + delta)
        self.assertAlmostEqual(w.selected()["x"], 141, delta=1)
        drag(stage, c, c - delta, True)
        self.assertEqual(w.idx, 1)
        self.assertAlmostEqual(w.selected()["x"], -141, delta=1)
        drag(stage, c, c + QPoint(0, 42))
        self.assertEqual(w.idx, 0)
        self.assertAlmostEqual(w.selected()["y"], 42 / s, delta=1)
        path = self.folder / "Three.mforge"
        save(w.p, path)
        self.assertEqual(w.p, load(path))
        w.history(False)
        self.assertEqual(w.p["layers"][0]["y"], 0)
        w.history(True)
        self.assertGreater(w.p["layers"][0]["y"], 0)

    def test_overlap_and_handles(self):
        self.import_three()
        w = self.w
        stage = w.stage
        c = stage.box()[0].center().toPoint()
        QTest.mouseClick(stage, L, Qt.AltModifier, c)
        self.assertEqual(w.idx, 1)
        top = stage.geometry_for(w.selected())[1][0].toPoint()
        drag(stage, top, (c + top) / 2)
        self.assertAlmostEqual(w.selected()["scale"], 50, delta=1)
        rot = stage.geometry_for(w.selected())[2].toPoint()
        drag(stage, rot, c + QPoint(90, 0))
        self.assertAlmostEqual(w.selected()["rotation"], 90, delta=1)
        QTest.mouseClick(w.timeline.viewport(), L, N, QPoint(80, 120))
        self.assertEqual(w.idx, 0)
        drag(stage, c, c + QPoint(42, 0))
        self.assertEqual(w.idx, 0)
        self.assertGreater(w.selected()["x"], 0)

    def test_timeline_full_duration(self):
        self.import_three()
        w = self.w
        v = w.timeline.viewport()
        drag(v, QPoint(236, 80), QPoint(276, 80), True)
        self.assertEqual(
            (w.selected()["start"], w.selected()["end"], w.p["frames"]), (8, 68, 68)
        )
        drag(v, QPoint(276, 80), QPoint(236, 80))
        self.assertEqual(w.selected()["start"], 0)
        drag(v, QPoint(63, 80), QPoint(63, 42))
        self.assertEqual(w.idx, 2)
        self.assertEqual(w.p["layers"][2]["kind"], "Image")
        w.timeline.zoom_by(None)
        self.assertEqual(w.timeline.horizontalScrollBar().maximum(), 0)

    def test_icons(self):
        for name in [*PATHS, "mark"]:
            img = icon(name).pixmap(24, 24).toImage()
            self.assertTrue(
                any(
                    img.pixelColor(x, y).alpha() > 50
                    for x in range(img.width())
                    for y in range(img.height())
                ),
                name,
            )
        self.assertFalse(self.w.track_tools["delete"].isEnabled())
        self.w.add()
        self.assertTrue(self.w.track_tools["delete"].isEnabled())
        self.w.track_tools["copy"].click()
        self.assertEqual(len(self.w.p["layers"]), 2)
        self.w.track_tools["delete"].click()
        self.assertEqual(len(self.w.p["layers"]), 1)

    def test_project_handoff(self):
        name = self.folder / "inbox"
        server = desktop.instance(name=name)
        desktop.receive(server, self.w)
        try:
            path = self.folder / "Example name 01.mforge"
            save(project(800, 600), path)
            self.assertIsNone(desktop.instance(str(path), name))
            wait_for(lambda: self.w.path == str(path))
            self.assertEqual(self.w.p["w"], 800)
        finally:
            server.close()


if __name__ == "__main__":
    unittest.main()
