"""Synthetic CPU benchmark for cache repeats, distinct frames and Eco sizing."""

import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from effects import effect
from model import layer, project, put
from preview import FrameCache, scale_for
from render import Renderer, image

app = QApplication([])
p = project(1920, 1080)
for i in range(4):
    d = layer("Star", p)
    d.update(x=300 * i - 450, rotation=i * 20)
    p["layers"].append(d)
put(d, "x", 0, -440)
put(d, "x", 60, 650)
d["fx"] = [effect(name) for name in ("Wave", "Gaussian blur", "RGB split")]
r = Renderer()


def bench(fn, frames):
    samples = []
    for f in frames:
        start = time.perf_counter()
        fn(f)
        samples.append(1000 * (time.perf_counter() - start))
    return round(statistics.median(samples), 3)


for mode in ("50%", "Eco"):
    s = scale_for(mode, 0.5, p)
    cache = FrameCache()
    budget = (12 if mode == "Eco" else 32) << 20

    def direct(f):
        return image(r.frame(p, f, s, True)).copy()

    def preview(f):
        return cache.render(r, p, f, s, False, budget)[0]

    direct(0)
    seq = range(10)
    print(
        mode,
        round(1920 * s),
        round(1080 * s),
        "direct ms",
        bench(direct, seq),
        "cold ms",
        bench(preview, seq),
        "repeat ms",
        bench(preview, seq),
        "hits",
        cache.hits,
        "bytes",
        cache.used,
    )
    for f in seq:
        assert preview(f) == direct(f)
