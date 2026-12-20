import copy
import os
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import av
import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import main
import media
from blend import MODES, Blender
from effects import FX, effect
from model import CURVES, layer, load, project, put, save, split, value
from output import export
from render import Renderer, image

app = QApplication.instance() or QApplication([])


def sample():
    p = project(192, 108, 24, 24)
    d = layer("Rectangle", p)
    d.update(width=58, height=58, color="#ff4040", gradient="Linear")
    put(d, "x", 0, -49, "Smooth")
    put(d, "x", 23, 49)
    p["layers"] = [d]
    return p


class Checks(unittest.TestCase):
    def setUp(self):
        self.errors = []
        self.hook = sys.excepthook
        sys.excepthook = lambda kind, err, tb: self.errors.append(err)
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.p = sample()
        self.d = self.p["layers"][0]
        self.r = Renderer()
        self.cache = media.CACHE
        self.recovery = main.RECOVERY
        media.CACHE = self.base
        main.RECOVERY = self.base / "recover"

    def tearDown(self):
        self.r.media.close()
        media.CACHE = self.cache
        main.RECOVERY = self.recovery
        self.temp.cleanup()
        app.processEvents()
        sys.excepthook = self.hook
        self.assertFalse(self.errors, str(self.errors))

    def test_curves_and_trim(self):
        for curve in CURVES:
            put(self.d, "x", 0, -50, curve)
            put(self.d, "x", 22, 50)
            self.assertEqual(value(self.d, "x", 22), 50)
            self.assertEqual(value(self.d, "x", -1), -50)
            self.assertTrue(np.isfinite(value(self.d, "x", 10)))
        put(self.d, "x", 0, -50, "Bezier", [0, 0, 1, 1])
        self.assertAlmostEqual(value(self.d, "x", 11), 0, places=4)
        fx = effect("Glow")
        put(fx, "radius", 0, 1)
        put(fx, "radius", 23, 24)
        self.d["fx"] = [fx]
        before = [self.r.frame(self.p, f) for f in range(24)]
        self.p["layers"].append(split(self.d, 9))
        for f, a in enumerate(before):
            np.testing.assert_array_equal(self.r.frame(self.p, f), a)

    def test_fidelity(self):
        self.d.update(
            name="മഴ", mask="Ellipse", rotation=37, fx=[effect(k) for k in FX]
        )
        path = self.base / "scene.mforge"
        save(self.p, path)
        b = load(path)
        self.assertEqual(b, self.p)
        np.testing.assert_array_equal(self.r.frame(b, 10), self.r.frame(self.p, 10))
        with self.assertRaises(ValueError):
            save({"x": float("nan")}, path)
        self.assertEqual(load(path), b)

    def test_layers(self):
        self.assertGreaterEqual(len(FX), 176)
        for kind in [
            "Text",
            "Drawing",
            "Star",
            "Hexagon",
            "Triangle",
            "Ellipse",
            "Rectangle",
        ]:
            d = layer(kind, self.p)
            d.update(
                points=[[[-40, 0], [40, 0]]],
                stroke=6,
                width=65,
                height=80,
                text="Hi",
                size=24,
            )
            self.p["layers"] = [d]
            a = self.r.frame(self.p, 0)
            self.assertGreater(np.ptp(a[:, :, 1]), 20, kind)
        for name in FX:
            d.update(fx=[effect(name)])
            a = self.r.frame(self.p, 0)
            self.assertEqual(a.shape, (108, 192, 4))
            self.assertEqual(a[:, :, 3].min(), 255)

    def test_gl(self):
        a = self.r.frame(self.p, 1)
        b = self.r.draw(self.d, self.p, 9, 192, 108, 1, False)
        b = (b * 0.6).astype("uint8")
        gl = Blender(True)
        if not gl.ctx:
            self.skipTest(gl.status)
        for mode in MODES:
            diff = np.abs(gl.mix(a, b, mode).astype(int) - Blender().mix(a, b, mode))
            self.assertLessEqual(diff.max(), 1, mode)
            self.assertTrue(gl.ctx)
        print("GL", gl.status)

    def test_fallback(self):
        b = self.r.frame(self.p, 1)
        gl = Blender()
        gl.ctx = object()
        np.testing.assert_array_equal(gl.mix(b, b, "Normal"), b)
        self.assertIn("fallback", gl.status)

    def test_large(self):
        self.p["frames"] = 150000
        self.p["layers"] = [
            dict(self.d, start=i * 10, end=i * 10 + 10) for i in range(10000)
        ]
        self.assertEqual(self.r.frame(self.p, 99995).shape, (108, 192, 4))
        self.p["layers"] = [dict(self.d, rotation=i, opacity=20) for i in range(50)]
        self.assertEqual(self.r.frame(self.p, 8).shape, (108, 192, 4))

    def test_image_budget(self):
        self.r.media.budget = 128
        a = self.r.frame(self.p, 4)
        path = self.base / "stíll.png"
        self.assertTrue(image(a).save(str(path)))
        self.p["layers"] = [media.inspect(str(path), self.p, 0)]
        np.testing.assert_array_equal(a, self.r.frame(self.p, 0))
        self.assertFalse(self.r.media.images)

    def test_export(self):
        for ext in ("mp4", "mov", "gif"):
            path = self.base / ("video." + ext)
            export(self.p, path)
            with av.open(str(path)) as c:
                frames = list(c.decode(video=0))
                self.assertEqual(len(frames), 24)
                self.assertEqual(frames[0].width, 192)
                if ext == "mp4":
                    err = np.abs(
                        frames[5].to_ndarray(format="rgb24").astype(int)
                        - self.r.frame(self.p, 5)[:, :, :3]
                    )
                    print("H264 mean absolute error", err.mean())
                    self.assertLess(err.mean(), 5)

    def test_proxy(self):
        path = self.base / "clip.mp4"
        export(self.p, path)
        self.p["layers"] = [media.inspect(str(path), self.p, 0)]
        media.generate_proxy(str(path))
        self.assertTrue(media.proxy(str(path)).exists())
        a = self.r.frame(self.p, 12)
        self.r.frame(self.p, 21, 0.5, True)
        np.testing.assert_array_equal(self.r.frame(self.p, 12), a)
        self.assertGreater(np.abs(self.r.frame(self.p, 0).astype(int) - a).mean(), 1)

    def test_cancel(self):
        path = self.base / "unmodified.mp4"
        path.write_bytes(b"old")
        with self.assertRaises(InterruptedError):
            export(self.p, path, cancel=lambda: True)
        self.assertEqual(path.read_bytes(), b"old")

    def test_audio(self):
        tone = self.base / "tone.wav"
        with wave.open(str(tone), "wb") as w:
            w.setparams((1, 2, 48000, 0, "NONE", ""))
            w.writeframes(
                (np.sin(np.arange(24000) * 440 * 2 * np.pi / 48000) * 5000)
                .astype("<i2")
                .tobytes()
            )
        d = media.inspect(str(tone), self.p, 6)
        self.assertEqual(d["kind"], "Audio")
        self.p["layers"] += [d, dict(d, start=9, end=21, volume=50)]
        path = self.base / "mix.wav"
        export(self.p, path)
        with wave.open(str(path)) as w:
            self.assertEqual(w.getnframes(), 48000)
            data = np.frombuffer(w.readframes(48000), "<i2").reshape(-1, 2)
            self.assertEqual(data[:11000].max(), 0)
            self.assertGreater(data[13000:18000].max(), 1000)
        path = self.base / "mux.mp4"
        export(self.p, path)
        with av.open(str(path)) as c:
            self.assertEqual(len(c.streams.audio), 1)
            self.assertEqual(len(list(c.decode(video=0))), 24)

    def test_window(self):
        w = main.Editor(self.p)
        w.show()
        try:
            QTest.qWait(50)
            self.assertGreater(w.stage.height(), 200)
            w.kind.setCurrentText("Star")
            w.add()
            w.fields[0][3].click()
            w.seek(8)
            w.fields[0][2].setValue(21)
            self.assertEqual(len(w.selected()["keys"]["x"]), 2)
            w.cut()
            self.assertEqual(len(w.p["layers"]), 3)
            w.history(False)
            self.assertEqual(len(w.p["layers"]), 2)
            w.history(True)
            w.recover_save()
            self.assertEqual(load(main.RECOVERY), w.p)
            QTest.mouseClick(
                w.timeline.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(191, 10)
            )
            self.assertEqual(w.f, 5)
            w.play()
            started = time.monotonic()
            while time.monotonic() - started < 0.35:
                app.processEvents()
                time.sleep(0.01)
            w.stop()
            self.assertGreater(w.f, 5)
            self.assertIsNotNone(w.stage.img)
        finally:
            w.dirty = False
            w.close()

    def test_matte_and_sampling(self):
        self.d.update(
            width=190,
            height=108,
            keys={},
            color="#ffffff",
            gradient="Solid",
            matte="Alpha above",
        )
        a = layer("Ellipse", self.p)
        a.update(width=20, height=20)
        self.p["layers"].append(a)
        frame = self.r.frame(self.p, 1)
        self.assertEqual(frame[54, 96, 0], 255)
        self.assertEqual(frame[54, 36, 0], 23)
        self.d["matte"] = "Inverse Alpha above"
        self.assertEqual(self.r.frame(self.p, 1)[54, 96, 0], 23)
        self.d["matte"] = "Luma above"
        self.assertLess(self.r.frame(self.p, 1)[54, 96, 0], 255)
        put(a, "x", 0, -60)
        put(a, "x", 2, 60)
        sharp = self.r.frame(self.p, 1)
        a["samples"] = 8
        self.assertFalse(np.array_equal(self.r.frame(self.p, 1), sharp))

    def test_transitions_and_fades(self):
        from model import transition

        for method in ["Fade", "Wipe", "Iris", "Defocus", "Zoom"]:
            d = copy.deepcopy(self.d)
            self.p["layers"] = [d]
            transition(d, method + " in", 15)
            transition(d, method + " out", 9)
            before = [self.r.frame(self.p, i) for i in [0, 4, 10, 13, 20, 23]]
            self.p["layers"].append(split(d, 11))
            for i, frame in zip([0, 4, 10, 13, 20, 23], before):
                np.testing.assert_array_equal(frame, self.r.frame(self.p, i))

    def test_collection(self):
        path = self.base / "sample.png"
        frame = self.r.frame(self.p, 0)
        image(frame).save(str(path))
        d = media.inspect(str(path), self.p, 0)
        self.p["layers"] = [d, d.copy()]
        media.collect(self.p, self.base / "collected")
        (self.base / "collected").rename(self.base / "relocated")
        path.unlink()
        p = load(self.base / "relocated/Project.mforge")
        self.assertEqual(len(list((self.base / "relocated/Media").iterdir())), 1)
        np.testing.assert_array_equal(self.r.frame(p, 0), frame)

    def test_graph(self):
        from curves import Graph

        g = Graph("Bezier", [0.25, 0.1, 0.25, 1])
        g.resize(400, 290)
        g.show()
        QTest.mouseClick(g, Qt.LeftButton, Qt.NoModifier, QPoint(125, 200))
        app.processEvents()
        self.assertNotEqual(g.handles[0], 0.25)
        g.close()

    def test_background(self):
        w = main.Editor(self.p)
        w.show()
        path = self.base / "background.mp4"
        snapshot = copy.deepcopy(self.p)
        w.task(lambda: export(snapshot, path, progress=w.progress.emit))
        w.seek(4)
        w.add()
        start = time.monotonic()
        while w.working and time.monotonic() - start < 8:
            app.processEvents()
            time.sleep(0.01)
        self.assertTrue(path.exists())
        self.assertFalse(w.working)
        self.assertEqual(len(snapshot["layers"]), 1)
        w.dirty = False
        w.close()

    def test_reject_invalid_project(self):
        path = self.base / "invalid.mforge"
        self.d["fx"] = [{"type": "Unknown", "enabled": True}]
        save(self.p, path)
        with self.assertRaises(ValueError):
            load(path)
        self.d["fx"] = []
        self.d["keys"]["x"][1][0] = 0
        save(self.p, path)
        with self.assertRaises(ValueError):
            load(path)

    def test_mouse_edits(self):
        w = main.Editor(self.p)
        w.show()
        try:
            app.processEvents()
            vp = w.timeline.viewport()
            for x1, x2 in ((166, 186), (286, 266), (226, 236)):
                QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, QPoint(x1, 40))
                QTest.mouseMove(vp, QPoint(x2, 40))
                QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, QPoint(x2, 40))
            self.assertEqual(
                (self.d["start"], self.d["end"], self.d["offset"]), (6, 22, 4)
            )
            w.kind.setCurrentText("Drawing")
            w.add()
            center = w.stage.rect().center()
            QTest.mousePress(w.stage, Qt.LeftButton, Qt.NoModifier, center)
            QTest.mouseMove(w.stage, center + QPoint(90, 10))
            QTest.mouseRelease(
                w.stage, Qt.LeftButton, Qt.NoModifier, center + QPoint(90, 10)
            )
            self.assertGreaterEqual(len(w.selected()["points"][0]), 2)
        finally:
            w.dirty = False
            w.close()


if __name__ == "__main__":
    unittest.main()
