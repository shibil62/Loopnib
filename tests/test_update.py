import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLineEdit, QListWidget
from test_desktop import Desktop as _Base
from test_desktop import QPoint, Qt, QTest, app, drag, export, load, save

import art
import curves
from effects import FX, effect, run
from filters import groups, heavy, source_ops
from model import put, value
from render import Renderer
from xml_import import apply_import, parse

sample = Path(__file__).resolve().parents[1] / "examples" / "Arrival.xml"


class Update(unittest.TestCase):
    setUp = _Base.setUp
    tearDown = _Base.tearDown
    import_three = _Base.import_three

    def test_registry(self):
        names = sum(groups.values(), [])
        self.assertEqual(len(groups), 12)
        self.assertEqual(len(names), len(FX))
        self.assertEqual(set(names), set(FX))
        self.assertTrue(heavy and heavy <= set(FX))
        a = np.random.default_rng(7).integers(0, 256, (90, 160, 4), dtype="u1")
        a[:, :, 3] = 255
        a[:15] = 0
        for name in FX.keys() - source_ops:
            with self.subTest(name=name):
                b = run(a.copy(), [effect(name)], 7, 0.25)
                self.assertEqual(b.shape, a.shape)
                self.assertEqual(b.dtype, a.dtype)
                self.assertFalse((b[:, :, :3] > b[:, :, 3:]).any())

    def test_search_and_curve(self):
        w = self.w
        w.new_kind("Rectangle")
        d = w.selected()
        put(d, "x", 0, 0)
        put(d, "x", 30, 80)

        def adjust():
            dlg = app.activeModalWidget()
            try:
                g = dlg.findChild(curves.Graph)
                for i, x, y in [(0, 0.16, 0.85), (2, 0.66, 1.12)]:
                    drag(g, g.pt(*g.handles[i : i + 2]).toPoint(), g.pt(x, y).toPoint())
            finally:
                dlg.accept()

        QTimer.singleShot(40, adjust)
        w.control_points()
        self.assertGreater(value(d, "x", 15), 50)
        np.testing.assert_allclose(
            d["keys"]["x"][0][3], [0.16, 0.85, 0.66, 1.12], atol=0.01
        )

        def find():
            dlg = app.activeModalWidget()
            try:
                dlg.findChild(QLineEdit).setText("spin blur")
                self.assertTrue(
                    dlg.findChild(QListWidget).currentItem().icon().isNull()
                )
                self.assertIn(
                    "Resource heavy", dlg.findChild(QListWidget).currentItem().toolTip()
                )
            finally:
                dlg.accept()

        QTimer.singleShot(40, find)
        w.add_effect()
        self.assertEqual(d["fx"][0]["type"], "Spin blur")
        w.copy_fx()
        w.new_kind("Ellipse")
        w.paste_fx()
        self.assertEqual(w.selected()["fx"], d["fx"])

    def test_paths(self):
        w = self.w
        s = w.stage
        c = s.box()[0].center().toPoint()
        w.new_kind("Drawing")
        drag(s, c, c + QPoint(55, 14))
        self.assertGreater(len(w.selected()["points"][0]), 1)
        w.new_kind("Vector")
        drag(s, c, c + QPoint(20, -40))
        for p in [c + QPoint(65, 20), c + QPoint(85, -30)]:
            QTest.mouseClick(s, Qt.LeftButton, Qt.NoModifier, p)
        d = w.selected()
        self.assertEqual(len(d["nodes"]), 3)
        self.assertNotEqual(d["nodes"][0][2], 0)
        QTest.mouseClick(s, Qt.LeftButton, Qt.ControlModifier, p)
        self.assertEqual(len(d["nodes"]), 2)
        length = art.drawing_path(d, 0).length()
        w.add_effect("Drawing Progress")
        self.assertAlmostEqual(
            art.drawing_path(d, 0).length() / length, 0.5, delta=0.04
        )
        w.add_effect("Stroke Taper")
        path = self.folder / "paths.mforge"
        save(w.p, path)
        np.testing.assert_array_equal(
            Renderer().frame(w.p, 0), Renderer().frame(load(path), 0)
        )

    def test_right_click(self):
        self.import_three()
        w = self.w
        QTest.mouseClick(
            w.stage, Qt.RightButton, Qt.NoModifier, w.stage.box()[0].center().toPoint()
        )
        actions = w.current_menu.actions()
        self.assertTrue(any("proxy" in a.text() for a in actions))
        w.current_menu.close()
        tl = w.timeline
        QTest.mouseClick(
            tl.viewport(),
            Qt.RightButton,
            Qt.NoModifier,
            QPoint(55, int(tl.ruler + 1.5 * tl.row)),
        )
        self.assertEqual(w.selected()["kind"], "Image")
        actions = w.current_menu.actions()
        self.assertTrue(any("Replace media" in a.text() for a in actions))
        next(a for a in actions if "Duplicate" in a.text()).trigger()
        w.current_menu.close()
        self.assertEqual(len(w.p["layers"]), 4)

    def test_xml(self):
        p, notes = parse(sample)
        self.assertFalse(notes)
        self.assertEqual(p["layers"][0]["keys"]["x"][0][2], "Bezier")
        w = self.w
        w.new_kind("Star")
        w.seek(6)
        apply_import(w, p, 2)
        self.assertEqual(w.selected()["fx"][0]["keys"]["radius"][-1][0], 59)
        apply_import(w, p, 1)
        self.assertEqual(w.selected()["start"], 6)
        self.assertEqual(w.selected()["end"], 54)
        path = self.folder / "test.mforge"
        save(w.p, path)
        self.assertEqual(load(path), w.p)
        with patch.object(w, "confirm", return_value=True):
            apply_import(w, p, 0)
        self.assertEqual(w.p, p)
        self.assertFalse(
            np.array_equal(Renderer().frame(p, 0), Renderer().frame(p, 35))
        )

    def test_missing_media_and_invalid_xml(self):
        f = self.folder / "input.xml"
        f.write_text(
            '<scene><video src="content://phone/clip.mp4"><effect id="unsupported"/></video></scene>'
        )
        p, notes = parse(f)
        self.assertEqual(len(notes), 2)
        self.assertFalse(p["layers"][0]["visible"])
        f.write_text("<!DOCTYPE scene><scene/>")
        with self.assertRaises(ValueError):
            parse(f)

    def test_text_and_time(self):
        w = self.w
        w.new_kind("Text")
        d = w.selected()
        d.update(text="MotionForge", size=28)
        put(d, "x", 0, -80)
        put(d, "x", 30, 80)
        for name in source_ops - {"Drawing Progress", "Stroke Taper"}:
            d["fx"] = [effect(name)]
            self.assertTrue(Renderer().frame(w.p, 15).any())
        d["fx"] = [
            effect(k)
            for k in ["Text Progress", "Glow", "RGB split", "Wave", "Color Balance"]
        ]
        w.p["frames"] = 10
        dest = self.folder / "edit.mp4"
        export(w.p, dest)
        import av

        with av.open(str(dest)) as stream:
            self.assertEqual(len(list(stream.decode(video=0))), 10)

    def test_local_font(self):
        with patch.object(art, "CACHE", self.folder):
            path = next(
                (
                    p
                    for p in [
                        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                        Path("C:/Windows/Fonts/arial.ttf"),
                    ]
                    if p.exists()
                ),
                None,
            )
            if not path:
                self.skipTest("No fixture font")
            self.assertTrue(art.import_font(path))
            self.assertEqual(len(list((self.folder / "fonts").iterdir())), 1)
            art.restore_fonts()
            with self.assertRaises(ValueError):
                art.import_font(sample)


del _Base
