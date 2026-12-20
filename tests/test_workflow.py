import sys
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from PySide6.QtCore import QPointF, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit, QListWidget
from test_desktop import Desktop as _Base
from test_desktop import QPoint, Qt, QTest, app, export, load, save, wait_for

import art
import media
import workspace
from model import layer, project
from output import audio_args
from preview import FrameCache, scale_for
from render import Renderer


def wheel(widget, dy=-120, mod=Qt.NoModifier):
    local = widget.rect().center()
    e = QWheelEvent(
        QPointF(local),
        QPointF(widget.mapToGlobal(local)),
        QPoint(),
        QPoint(0, dy),
        Qt.NoButton,
        mod,
        Qt.NoScrollPhase,
        False,
    )
    app.sendEvent(widget, e)
    app.processEvents()


class Workflow(unittest.TestCase):
    setUp = _Base.setUp
    tearDown = _Base.tearDown

    def test_deliberate_wheel(self):
        w = self.w
        w.new_kind("Ellipse")
        app.processEvents()
        field = next(box for _, k, box, _ in w.fields if k == "scale")
        bar = w.scroll.verticalScrollBar()
        w.scroll.ensureWidgetVisible(field)
        bar.setValue(0)
        wheel(field)
        self.assertEqual(w.selected()["scale"], 100)
        self.assertGreater(bar.value(), 0)
        QTest.mouseClick(field.lineEdit(), Qt.LeftButton)
        wheel(field)
        self.assertEqual(w.selected()["scale"], 99)
        w.stage.setFocus()
        wheel(field)
        self.assertEqual(w.selected()["scale"], 99)
        c = w.scroll.widget().findChild(QComboBox)
        prev = c.currentText()
        wheel(c)
        self.assertEqual(prev, c.currentText())

    def test_effect_scroll(self):
        w = self.w
        w.new_kind("Text")
        for name in ["Box Blur", "Spin blur", "Color Balance"]:
            w.add_effect(name)
            app.processEvents()
            bar = w.scroll.verticalScrollBar()
            self.assertGreater(bar.value(), 0)
            self.assertTrue(
                0
                <= w.effect_headers[-1].y() - bar.value()
                < w.scroll.viewport().height()
            )
            prev = bar.value()
            w.refresh()
            app.processEvents()
            self.assertEqual(bar.value(), prev)

    def test_timeline_edits(self):
        w = self.w
        w.p["layers"] = [layer("Rectangle", w.p) for _ in range(60)]
        w.idx = 59
        w.refresh()
        app.processEvents()
        tl = w.timeline
        wheel(tl.viewport())
        self.assertEqual(tl.verticalScrollBar().value(), tl.row * 3)
        z = tl.zoom
        wheel(tl.viewport(), 120, Qt.ControlModifier)
        self.assertGreater(tl.zoom, z)
        d = w.selected()
        w.seek(15)
        w.track_tools["trimLeft"].click()
        w.seek(32)
        w.track_tools["trimRight"].click()
        self.assertEqual((d["start"], d["end"], d["offset"]), (15, 32, 15))
        QTest.mouseClick(
            tl.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(tl.gutter + 1, 8)
        )
        w.seek(0)
        w.track_tools["place"].click()
        self.assertEqual((d["start"], d["end"], d["offset"]), (0, 17, 15))
        w.seek(57)
        w.clip_command("place")
        self.assertEqual(w.p["frames"], 74)
        w.history(False)
        self.assertEqual(w.selected()["start"], 0)

    def test_font_filter(self):
        w = self.w
        from PySide6.QtGui import QFontDatabase

        name = QFontDatabase.families()[0]
        with patch.object(art, "imported", {name}):
            w.new_kind("Text")
            body = w.scroll.widget()
            only = body.findChild(QCheckBox)
            only.click()
            box = next(
                b
                for b in body.findChildren(QComboBox)
                if b.count() == 1 and b.itemText(0) == name
            )
            search = next(
                b
                for b in body.findChildren(QLineEdit)
                if b.placeholderText() == "Search fonts"
            )
            search.setText("NoSuchFamily742")
            self.assertEqual(box.count(), 0)
            search.setText(name.upper())
            self.assertEqual(box.count(), 1)
            box.textActivated.emit(name)
            self.assertEqual(w.selected()["font"], name)

    def test_recent(self):
        w = self.w
        with patch.object(workspace, "CACHE", self.folder):
            for n in ("clip", "art", "clip"):
                w.path = str(self.folder / (n + ".mforge"))
                self.assertTrue(w.write())
            self.assertEqual(len(workspace.recent()), 2)

            def select():
                dlg = app.activeModalWidget()
                dlg.findChild(QLineEdit).setText("art.mforge")
                self.assertEqual(dlg.findChild(QListWidget).currentRow(), 1)
                dlg.done(1)

            QTimer.singleShot(40, select)
            workspace.projects(w)
            self.assertTrue(w.path.endswith("art.mforge"))
            w.dirty = True
            with patch.object(w, "confirm", return_value=False):
                w.open_file(workspace.recent()[-1])
            self.assertTrue(w.path.endswith("art.mforge"))

    def test_audio_extraction(self):
        w = self.w
        tone = self.folder / "tone.wav"
        with wave.open(str(tone), "wb") as fp:
            fp.setparams((1, 2, 48000, 0, "NONE", ""))
            fp.writeframes(
                (np.sin(np.arange(48000) * 0.06) * 12000).astype("<i2").tobytes()
            )
        p = project(160, 90, 24, 24)
        p["layers"] = [media.inspect(str(tone), p, 0)]
        src = self.folder / "tone.mp4"
        export(p, src)
        w.add_media([str(src)])
        v = w.selected()
        self.assertTrue(v["audio"])
        w.seek(4)
        w.clip_command("trimLeft")
        w.seek(18)
        w.clip_command("trimRight")
        menu = w.make_menu()
        next(a for a in menu.actions() if a.text().startswith("Extract")).trigger()
        d = w.selected()
        self.assertEqual(
            (d["kind"], d["start"], d["end"], d["offset"]), ("Audio", 4, 18, 4)
        )
        self.assertTrue(v["muted"])
        import av

        from output import extract_file

        for ext in ("wav", "mp3"):
            out = self.folder / ("clip." + ext)
            extract_file(w.p, v, out)
            with av.open(str(out)) as c:
                samples = sum(frame.samples for frame in c.decode(audio=0))
                self.assertAlmostEqual(
                    samples / c.streams.audio[0].rate, 14 / 24, delta=0.04
                )
        with self.assertRaises(ValueError):
            extract_file(w.p, v, src)
        wait_for(lambda: str(src) in w.timeline.waves.cache)
        rate, data = w.timeline.waves.cache[str(src)]
        self.assertGreater(data.max(), 40)
        self.assertEqual(rate, 100)
        app.processEvents()
        w.timeline.viewport().grab()
        self.assertTrue(w.timeline.waves.lines)
        volume = next(box for _, k, box, _ in w.fields if k == "volume")

        def level(percent):
            volume.setValue(percent)
            path = self.folder / f"out{percent}.wav"
            export(w.p, path)
            with wave.open(str(path)) as out:
                a = np.frombuffer(out.readframes(48000), "<i2").reshape(-1, 2)
                self.assertEqual(abs(a[:7000]).max(), 0)
                return abs(a[9000:30000]).mean()

        self.assertAlmostEqual(level(50) / level(100), 0.5, delta=0.01)
        self.assertEqual(audio_args(w.p)[0].count("-i"), 1)
        w.toggle_mute()
        self.assertEqual(audio_args(w.p), ([], []))
        path = self.folder / "edit.mforge"
        save(w.p, path)
        self.assertEqual(load(path), w.p)

    def test_budget_and_invalidation(self):
        cache = FrameCache()
        p = project(640, 360)
        d = layer("Star", p)
        p["layers"] = [d]
        r = Renderer()

        def render(f, budget=1 << 20):
            return cache.render(r, p, f, 0.5, False, budget)

        img, hit = render(0)
        self.assertFalse(hit)
        self.assertTrue(render(1)[1])
        d["x"] = 80
        changed, hit = render(1)
        self.assertFalse(hit)
        self.assertNotEqual(img, changed)
        self.assertFalse(render(2, 8)[1])
        self.assertLessEqual(cache.used, 8)
        p["w"], p["h"] = 3840, 2160
        self.assertLess(scale_for("Eco", 1, p), scale_for("Adaptive", 1, p))
        self.assertEqual(scale_for("100%", 0.125, p), 1)


del _Base
