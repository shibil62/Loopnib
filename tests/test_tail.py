import unittest

import test_desktop as ui

from model import layer, load, project, save


class Tail(unittest.TestCase):
    setUp = ui.Desktop.setUp
    tearDown = ui.Desktop.tearDown

    def test_three_minutes(self):
        w = self.w
        w.p = project(160, 90, 30, 5400)
        w.p["layers"] = [layer("Rectangle", w.p)]
        w.idx = 0
        w.p["markers"] = [[10, "intro"], [3600, "out"]]
        w.refresh()
        w.seek(3600)
        w.clip_command("trimRight")
        self.assertEqual(w.p["frames"], 3600)
        self.assertEqual(w.f, 3599)
        self.assertEqual(w.p["markers"], [[10, "intro"]])
        path = self.folder / "test.mforge"
        save(w.p, path)
        self.assertEqual(load(path)["frames"], 3600)
        w.history(False)
        self.assertEqual((w.p["frames"], len(w.p["markers"])), (5400, 2))
        w.history(True)
        self.assertEqual(w.p["frames"], 3600)

    def test_other_layer_and_background(self):
        from unittest.mock import patch

        from PySide6.QtWidgets import QMessageBox

        w = self.w
        w.p["layers"] = [layer("Rectangle", w.p) for _ in range(2)]
        w.idx = 1
        w.seek(30)
        w.clip_command("trimRight")
        self.assertEqual(w.p["frames"], 60)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            w.end_here()
        self.assertEqual([d["end"] for d in w.p["layers"]], [30, 30])
        w.history(False)
        w.idx = 0
        w.delete()
        self.assertEqual(w.p["frames"], 30)
        w.p["frames"] = 60
        w.fit_end()
        self.assertEqual(w.p["frames"], 30)

    def test_drag_and_extend(self):
        w = self.w
        w.p["layers"] = [layer("Rectangle", w.p)]
        w.idx = 0
        w.refresh()
        tl = w.timeline
        tl.zoom = 4

        def point(f):
            return ui.QPoint(round(tl.ox() + tl.zoom * f), tl.ruler + tl.row // 2)

        ui.drag(tl.viewport(), point(60), point(40))
        self.assertEqual(w.p["frames"], 40)
        ui.drag(tl.viewport(), point(40), point(50))
        self.assertEqual(w.p["frames"], 50)

    def test_update(self):
        from updates import newer

        release = dict(tag_name="v1.0.1", draft=False, prerelease=False)
        self.assertEqual(newer(release), "v1.0.1")
        self.assertFalse(newer(dict(release, prerelease=True)))
        self.assertFalse(newer(dict(release, tag_name="v1.0.0")))
