import unittest
from pathlib import Path
from unittest.mock import patch

from test_desktop import Desktop as _Base
from test_desktop import export, load, wait_for

import media
from model import project
from preview import FrameCache, paused_scale
from render import Renderer, image


class Pause(unittest.TestCase):
    setUp = _Base.setUp
    tearDown = _Base.tearDown

    def test_orbit(self):
        w = self.w
        w.quality.setCurrentText("12%")
        w.reset(load(Path(__file__).resolve().parents[1] / "examples" / "Orbit.mforge"))
        w.seek(52)
        w.play()
        wait_for(
            lambda: w.f >= 55 and w.stage.img is not None and w.stage.img.width() == 154
        )
        self.assertFalse(w.detail_visible)
        w.play()
        at = w.f
        wait_for(lambda: w.detail_visible and not w.busy)
        self.assertEqual(at, w.f)
        self.assertEqual(w.stage.img.width(), 1280)
        self.assertEqual(w.stage.img, image(Renderer().frame(w.p, at, 1, True)).copy())
        w.play()
        wait_for(lambda: not w.detail_visible and w.stage.img.width() == 154)
        w.stop()
        for f in [12, 44, 76, 99]:
            w.seek(f)
        wait_for(
            lambda: w.detail_visible and not w.busy and not w.detail_timer.isActive()
        )
        self.assertEqual(w.stage.img, image(Renderer().frame(w.p, 99, 1, True)).copy())

    def test_pause_during_playback_restart(self):
        w = self.w
        w.quality.setCurrentText("25%")
        w.new_kind("Text")
        wait_for(lambda: not w.busy)
        w.refine()
        w.play()
        wait_for(lambda: not w.busy and w.stage.img.width() == 80)
        self.assertFalse(w.detail_visible)
        w.seek(w.p["frames"] - 2)
        w.start_time -= w.p["frames"] / w.p["fps"]
        w.tick()
        wait_for(lambda: w.detail_visible and not w.busy)
        self.assertEqual(w.f, w.p["frames"] - 1)
        self.assertEqual(w.stage.img.width(), 320)

    def test_proxy_pause(self):
        with patch.object(media, "CACHE", self.folder):
            p = project(160, 90, 24, 6)
            src = self.folder / "src.mp4"
            p["bg"] = "#ee0000"
            export(p, src)
            small = media.proxy(str(src))
            p["bg"] = "#0000ee"
            export(p, small)
            p["layers"] = [media.inspect(str(src), p, 0)]
            cache = FrameCache()
            r = Renderer()
            try:

                def read(detail):
                    return cache.render(r, p, 1, 1, False, 1024 * 1024, detail=detail)[
                        0
                    ].pixelColor(30, 30)

                self.assertGreater(read(False).blue(), 200)
                self.assertGreater(read(True).red(), 200)
                self.assertGreater(read(False).blue(), 200)
            finally:
                r.media.close()

    def test_pause_budget(self):
        p = project(3840, 2160)
        self.assertAlmostEqual(paused_scale("Eco", 0.125, p, 1), 1 / 3)
        self.assertEqual(paused_scale("Adaptive", 0.125, p, 1), 0.5)
        self.assertEqual(paused_scale("100%", 1, p, 0.15), 1)


del _Base
