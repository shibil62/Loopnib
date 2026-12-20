import subprocess
import unittest
import wave

import numpy as np
import test_desktop as ui

from effects import effect
from model import layer, load, project, put, save, split, value
from output import FF, audio_args, export, extract_file
from render import Renderer


class Automation(unittest.TestCase):
    setUp = ui.Desktop.setUp
    tearDown = ui.Desktop.tearDown

    def test_volume(self):
        w = self.w
        path = self.folder / "stereo.wav"
        with wave.open(str(path), "wb") as f:
            f.setparams((2, 2, 48000, 0, "NONE", ""))
            f.writeframes(
                np.tile(np.array([10000, -5000], dtype="<i2"), 96000).tobytes()
            )
        w.add_media([str(path)])
        d = w.selected()
        box, button = next((b, k) for _, name, b, k in w.fields if name == "volume")
        self.assertFalse(button.isHidden())
        box.setValue(0)
        button.click()
        w.seek(24)
        box.setValue(100)
        self.assertEqual(len(d["keys"]["volume"]), 2)
        put(d, "volume", 0, 0, "Bezier", [0.6, 0, 0.9, 0.5])
        put(d, "volume", 24, 100, "Hold")
        put(d, "volume", 36, 25)
        out = self.folder / "mix.wav"
        export(w.p, out)
        with wave.open(str(out)) as f:
            samples = np.frombuffer(f.readframes(96000), "<i2").reshape(-1, 2)
        for t in (0, 5, 12, 23, 24, 35, 36, 42):
            np.testing.assert_allclose(
                samples[t * 2000], np.array([100, -50]) * value(d, "volume", t), atol=3
            )
        args, filters = audio_args(w.p, 12)
        audio = subprocess.check_output(
            [
                FF,
                "-v",
                "error",
                *args,
                "-filter_complex",
                ";".join(filters),
                "-map",
                "[mix]",
                "-t",
                "0.1",
                "-f",
                "s16le",
                "-",
            ]
        )
        self.assertAlmostEqual(
            np.frombuffer(audio, "<i2")[0], value(d, "volume", 12) * 100, delta=3
        )
        right = split(d, 12)
        extract_file(w.p, right, out)
        with wave.open(str(out)) as f:
            self.assertAlmostEqual(
                np.frombuffer(f.readframes(1), "<i2")[0],
                value(d, "volume", 12) * 100,
                delta=3,
            )

    def test_mask(self):
        p = project(160, 90, 24, 60)
        d = layer("Rectangle", p)
        p["layers"] = [d]
        d.update(width=80, height=40)
        fx = effect("Shape Mask")
        d["fx"] = [fx]
        p["bg"] = "#ffffff"
        renderer = Renderer()
        frame = renderer.frame(p, 0)
        self.assertEqual(frame[45, 80].tolist(), [255] * 4)
        self.assertEqual(frame[2, 80].tolist(), [0, 0, 0, 255])
        fx.update(exclude=0, red=255)
        path = self.folder / "mask.mforge"
        save(p, path)
        frame = renderer.frame(load(path), 0)
        self.assertEqual(frame[45, 80].tolist(), [255, 0, 0, 255])
        self.assertEqual(frame[2, 80].tolist(), [255] * 4)
        renderer.media.close()

    def test_guide_and_mask_controls(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QComboBox, QListWidget, QPushButton, QTextBrowser

        w = self.w

        def read():
            dlg = ui.app.activeModalWidget()
            try:
                nav = dlg.findChild(QListWidget)
                view = dlg.findChild(QTextBrowser)
                text = []
                for i in range(nav.count()):
                    nav.setCurrentRow(i)
                    text.append(view.toPlainText())
                self.assertIn("Volume keyframes", " ".join(text))
                self.assertIn("Shape Mask", " ".join(text))
            finally:
                dlg.accept()

        QTimer.singleShot(30, read)
        next(b for b in w.findChildren(QPushButton) if b.text() == "Guide").click()
        w.new_kind("Rectangle")
        w.add_effect("Shape Mask")
        w.effect_headers[0].click()
        mode = next(
            c
            for c in w.scroll.widget().findChildren(QComboBox)
            if c.currentText() == "Exclude"
        )
        mode.textActivated.emit("Include")
        self.assertEqual(w.selected()["fx"][0]["exclude"], 0)

    def test_detach_curve(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QComboBox, QPushButton

        w = self.w
        w.new_kind("Rectangle")
        d = w.selected()
        d.update(kind="Video", audio=True)
        put(d, "volume", 0, 0)
        put(d, "volume", 24, 100)
        w.detach_audio()
        self.assertTrue(d["muted"])
        self.assertEqual(w.selected()["keys"]["volume"], d["keys"]["volume"])

        def edit():
            dlg = ui.app.activeModalWidget()
            try:
                self.assertIn("volume", dlg.findChild(QComboBox).currentText())
                next(
                    b for b in dlg.findChildren(QPushButton) if b.text() == "S curve"
                ).click()
            finally:
                dlg.accept()

        QTimer.singleShot(20, edit)
        next(
            b
            for b in w.scroll.widget().findChildren(QPushButton)
            if b.text() == "Volume curve…"
        ).click()
        self.assertEqual(w.selected()["keys"]["volume"][0][2], "Bezier")
        self.assertEqual(d["keys"]["volume"][0][2], "Linear")

    def test_mono_video_with_bars(self):
        import av

        from media import inspect

        source = self.folder / "camera.mp4"
        subprocess.run(
            [
                FF,
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=white:s=160x90:r=30",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=44100",
                "-t",
                "2",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                "-ac",
                "1",
                str(source),
            ],
            check=True,
        )
        p = project(160, 90, 30, 60)
        d = inspect(str(source), p, 0)
        put(d, "volume", 0, 0, "Bezier", [0.5, 0, 0.5, 1])
        put(d, "volume", 30, 100)
        bars = layer("Rectangle", p)
        bars.update(width=160, height=60, fx=[effect("Shape Mask")])
        p["layers"] = [d, bars]
        path = self.folder / "edit.mforge"
        save(p, path)
        out = self.folder / "edit.mp4"
        export(load(path), out)
        with av.open(str(out)) as c:
            image = next(c.decode(video=0)).to_ndarray(format="rgb24")
            self.assertLess(image[:10].mean(), 5)
            self.assertGreater(image[40:50].mean(), 245)
        audio = np.frombuffer(
            subprocess.check_output(
                [
                    FF,
                    "-v",
                    "error",
                    "-i",
                    str(out),
                    "-vn",
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "-",
                ]
            ),
            dtype="<f4",
        )
        self.assertGreater(audio[-10000:].std(), 0.01)
        self.assertLess(audio[:3000].std(), audio[-10000:].std() / 10)
