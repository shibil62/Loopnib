"""Render the included project and validate full frame count, timings and dimensions."""

import sys
import tempfile
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
import av
from PySide6.QtWidgets import QApplication

from model import load
from output import export
from render import Renderer

app = QApplication([])
p = load(root / "examples/Orbit.mforge")
r = Renderer()
start = time.monotonic()
for i in range(60):
    r.frame(p, i, 0.5, True)
print("Preview ms/frame", round((time.monotonic() - start) * 1000 / 60, 2))
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "render.mp4"
    start = time.monotonic()
    export(p, path)
    print("Encode seconds", round(time.monotonic() - start, 2))
    with av.open(str(path)) as c:
        for i, frame in enumerate(c.decode(video=0)):
            assert frame.width == p["w"] and frame.height == p["h"]
            assert abs(frame.time - i / p["fps"]) < 0.0001
        assert i + 1 == p["frames"]
    print("Frames verified", i + 1)
if sys.platform == "linux":
    import resource

    print("Parent peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print("Child peak KiB", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
