"""Shared source geometry for selection, preview and export."""

import hashlib
import random
from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QPainterPath, QTransform

from filters import options
from media import CACHE
from model import value

imported = set()
font_revision = 0


def import_font(path):
    data = Path(path).read_bytes()
    index = QFontDatabase.addApplicationFontFromData(data)
    families = QFontDatabase.applicationFontFamilies(index)
    if not families:
        raise ValueError("Qt cannot read this font. Try a desktop TTF or OTF file.")
    root = CACHE / "fonts"
    root.mkdir(parents=True, exist_ok=True)
    (root / (hashlib.sha256(data).hexdigest() + ".font")).write_bytes(data)
    global font_revision
    font_revision += 1
    imported.update(families)
    return families


def restore_fonts():
    for file in (CACHE / "fonts").glob("*.font"):
        try:
            idx = QFontDatabase.addApplicationFontFromData(file.read_bytes())
            imported.update(QFontDatabase.applicationFontFamilies(idx))
        except OSError:
            continue


def text_path(d, t, fps):
    opts = options(d, t)
    size = max(1, min(2000, value(d, "size", t)))
    font = QFont(d["font"])
    font.setPixelSize(round(size))
    text = d["text"]
    leading = 1.18
    for k, p in opts.items():
        if k == "Count Up/Down":
            f = min(1, max(0, (t - d["offset"]) / max(1, d["end"] - d["start"] - 1)))
            text = (
                f"{p['start'] + (p['end'] - p['start']) * f:.{round(p['decimals'])}f}"
            )
        if k == "Text Progress":
            text = text[: round(len(text) * p["progress"] / 100)]
        if k == "Text Randomizer":
            rng = random.Random(int(t) + round(p["seed"]))
            text = "".join(
                rng.choice("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                if not ch.isspace() and rng.random() < p["amount"]
                else ch
                for ch in text
            )
        if k == "Timecode":
            n = max(0, round(t + p["offset"]))
            text = f"{n // (fps * 60):02}:{n // fps % 60:02}:{n % fps:02}"
        if k == "Text Spacing":
            font.setLetterSpacing(QFont.AbsoluteSpacing, p["tracking"])
            leading = p["leading"]
    path = QPainterPath()
    for i, line in enumerate(text.splitlines()):
        y = i * size * leading
        if "Text Transform" not in opts:
            path.addText(0, y, font, line)
        else:
            p = opts["Text Transform"]
            metrics = QFontMetricsF(font)
            x = 0
            for j, ch in enumerate(line):
                glyph = QPainterPath()
                glyph.addText(0, 0, font, ch)
                tr = QTransform()
                tr.translate(x, y - j * p["rise"])
                tr.rotate(p["angle"])
                path.addPath(tr.map(glyph))
                x += metrics.horizontalAdvance(ch)
    path.translate(-path.boundingRect().center())
    return path


def drawing_path(d, t):
    path = QPainterPath()
    if d["kind"] == "Vector":
        nodes = d.get("nodes", [])
        if not nodes:
            return path
        path.moveTo(*nodes[0][:2])
        for a, b in zip(nodes, nodes[1:] + (nodes[:1] if d.get("closed") else [])):
            path.cubicTo(a[0] + a[2], a[1] + a[3], b[0] - b[2], b[1] - b[3], b[0], b[1])
        if d.get("closed"):
            path.closeSubpath()
    else:
        for line in d["points"]:
            if not line:
                continue
            path.moveTo(*line[0])
            if len(line) == 1:
                path.lineTo(line[0][0] + 0.01, line[0][1])
            for pt in line[1:]:
                path.lineTo(*pt)
    progress = options(d, t).get("Drawing Progress", {}).get("progress", 100)
    if progress >= 100:
        return path
    result = QPainterPath()
    remaining = path.length() * progress / 100
    for poly in path.toSubpathPolygons():
        if remaining <= 0:
            break
        result.moveTo(poly[0])
        for idx in range(1, len(poly)):
            a, b = poly[idx - 1], poly[idx]
            v = b - a
            dist = (v.x() ** 2 + v.y() ** 2) ** 0.5
            if dist > remaining:
                result.lineTo(a + v * (remaining / dist))
                return result
            result.lineTo(b)
            remaining -= dist
    return result


def taper(q, path, width, brush, params):
    from PySide6.QtCore import QLineF, Qt
    from PySide6.QtGui import QPen

    pen = QPen(brush, 1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    q.setBrush(Qt.NoBrush)
    for line in path.toSubpathPolygons():
        segments = [QLineF(line[i - 1], line[i]) for i in range(1, len(line))]
        total = sum(seg.length() for seg in segments)
        if total == 0:
            continue
        position = 0
        for seg in segments:
            count = max(1, min(1024, round(seg.length() / 2)))
            for i in range(count):
                t = (position + (i + 0.5) * seg.length() / count) / total
                factor = (
                    (1 - t) ** 2 * params["startWidth"]
                    + 2 * t * (1 - t) * params["middle"]
                    + t * t * params["endWidth"]
                )
                pen.setWidthF(max(0.02, factor * width))
                q.setPen(pen)
                q.drawLine(seg.pointAt(i / count), seg.pointAt((i + 1) / count))
            position += seg.length()
