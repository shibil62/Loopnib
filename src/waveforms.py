"""Peak summaries for visible timeline rows. One cancellable decoder, no PCM retained."""

import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import av
import numpy as np
from PySide6.QtCore import QLineF, QObject, Signal
from PySide6.QtGui import QColor, QPen


def peaks(path, cancel):
    rate = 100
    block = 80
    tail = np.empty(0, "f")
    data = bytearray()
    with av.open(path) as container:
        audio = container.streams.audio[0]
        audio.thread_count = 1
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=8000)

        def consume(frame):
            nonlocal tail, rate, block, data
            samples = np.concatenate((tail, frame.to_ndarray().ravel()))
            n = samples.size // block * block
            if n:
                top = np.abs(samples[:n].reshape(-1, block)).max(axis=1)
                data.extend(np.clip(top * 255, 0, 255).astype("u1").tobytes())
            tail = samples[n:].copy()
            if len(data) >= 360000:
                n = len(data) // 2 * 2
                old = np.frombuffer(data, dtype="u1", count=n)
                compact = bytearray(old.reshape(-1, 2).max(axis=1).tobytes())
                if n < len(data):
                    tail = np.concatenate(
                        (np.full(block, data[-1] / 255, dtype="f"), tail)
                    )
                data = compact
                block *= 2
                rate /= 2

        for chunk in container.decode(audio):
            if cancel.is_set():
                return None
            for frame in resampler.resample(chunk):
                consume(frame)
        for frame in resampler.resample(None):
            consume(frame)
        if len(tail):
            data.append(min(255, int(np.max(np.abs(tail)) * 255)))
    return rate, np.frombuffer(bytes(data), dtype="u1")


class Waves(QObject):
    completed = Signal(str, object, object)

    def __init__(self, timeline):
        super().__init__(timeline)
        self.timeline = timeline
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.completed.connect(self.receive)
        self.reset()

    def reset(self):
        if hasattr(self, "cancel"):
            self.cancel.set()
        self.cancel = threading.Event()
        self.pending = set()
        self.cache = OrderedDict()
        self.lines = OrderedDict()

    def close(self):
        self.cancel.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def receive(self, path, event, result):
        if event != self.cancel or event.is_set():
            return
        self.pending.discard(path)
        if result is None:
            self.timeline.win.statusBar().showMessage(
                "Waveform unavailable for " + path, 5000
            )
        self.cache[path] = result
        while len(self.cache) > 64:
            self.cache.popitem(last=False)
        self.timeline.viewport().update()

    def draw(self, q, d, x, left, right, y, zoom, fps):
        path = d["path"]
        if not path:
            return
        if path not in self.cache:
            if path not in self.pending and len(self.pending) < 8:
                self.pending.add(path)
                event = self.cancel

                def work():
                    if event.is_set():
                        return
                    try:
                        result = peaks(path, event)
                    except Exception:
                        result = None
                    if not event.is_set():
                        self.completed.emit(path, event, result)

                self.pool.submit(work)
            return
        self.cache.move_to_end(path)
        result = self.cache[path]
        if result is None:
            return
        rate, a = result
        from model import value

        envelope = tuple(
            (t, v, mode, tuple(h)) for t, v, mode, h in d["keys"].get("volume", [])
        )
        key = (path, x, left, right, zoom, fps, d["offset"], d["volume"], envelope)
        if key not in self.lines:
            pixels = np.arange(int(left) + 4, int(right) - 3, 2)
            offsets = np.maximum(
                0, ((d["offset"] + (pixels - x) / zoom) * rate / fps).astype(int)
            )
            ends = np.maximum(
                offsets + 1,
                ((d["offset"] + (pixels + 2 - x) / zoom) * rate / fps).astype(int),
            )
            lines = []
            for px, lo, hi in zip(pixels, offsets, ends):
                if lo >= len(a):
                    break
                size = max(
                    0.35,
                    min(
                        5,
                        float(a[lo:hi].max())
                        * min(
                            400,
                            max(0, value(d, "volume", d["offset"] + (px - x) / zoom)),
                        )
                        / 4000,
                    ),
                )
                lines.append(QLineF(float(px), -size, float(px), size))
            self.lines[key] = lines
            while len(self.lines) > 48:
                self.lines.popitem(last=False)
        q.save()
        q.translate(0, y + 27)
        q.setPen(
            QPen(
                QColor(
                    "#83908f"
                    if d.get("muted")
                    else "#a1ebd6"
                    if d["kind"] == "Audio"
                    else "#a0c5ee"
                ),
                1.3,
            )
        )
        if self.lines[key]:
            q.drawLines(self.lines[key])
        q.restore()
