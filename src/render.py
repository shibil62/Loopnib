import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from art import drawing_path, text_path
from blend import Blender
from effects import run
from filters import clock, options, over
from media import Media
from model import PROPS, value

FORMAT = QImage.Format_RGBA8888_Premultiplied


def image(a):
    return QImage(a.data, a.shape[1], a.shape[0], a.strides[0], FORMAT)


def poly(count, inner):
    return QPolygonF(
        [
            QPointF(
                math.sin(i * math.pi / count) * (inner if i % 2 else 1),
                -math.cos(i * math.pi / count) * (inner if i % 2 else 1),
            )
            for i in range(count * 2)
        ]
    )


class Renderer:
    def __init__(self, gpu=False, budget=64 << 20):
        self.media = Media(budget)
        self.sizes = {}
        self.thumb_requests = set()
        self.thumbs = {}
        self.blend = Blender(gpu)

    def frame(self, p, f, s=1, preview=False):
        w, h = max(1, round(p["w"] * s)), max(1, round(p["h"] * s))
        b = np.empty((h, w, 4), "u1")
        b[:] = QColor(p["bg"]).getRgb()
        layers = p["layers"]
        skip = False
        for i, d in enumerate(layers):
            if skip:
                skip = False
                continue
            skip = d.get("matte", "None") != "None"
            if not self.active(d, f):
                continue
            # Direct painter path avoids allocating a full intermediate for simple tracks.
            if (
                not skip
                and d["blend"] == "Normal"
                and not d["fx"]
                and d.get("samples", 1) == 1
                and not self.blend.ctx
            ):
                self.draw(d, p, f, w, h, s, preview, b)
                continue
            self.backdrop = b
            a = self.sample(d, p, f, w, h, s, preview)
            matte = d.get("matte", "None")
            if matte != "None":
                import cv2 as cv

                if i + 1 < len(layers) and self.active(layers[i + 1], f):
                    source = self.sample(layers[i + 1], p, f, w, h, s, preview)
                    alpha = (
                        source[:, :, 3]
                        if "Alpha" in matte
                        else cv.cvtColor(source, cv.COLOR_RGBA2GRAY)
                    )
                else:
                    alpha = np.zeros((h, w), "u1")
                if "Inverse" in matte:
                    alpha = 255 - alpha
                a = cv.multiply(a, cv.merge([alpha] * 4), scale=1 / 255)
            b = self.blend.mix(b, a, d["blend"])
        return b

    @staticmethod
    def active(d, f):
        return d["visible"] and d["start"] <= f < d["end"] and d["kind"] != "Audio"

    def sample(self, d, p, f, w, h, s, preview):
        import cv2 as cv

        opts = options(d, f - d["start"] + d["offset"])
        if "Time Quantization" in opts:
            step = round(opts["Time Quantization"]["step"])
            f = d["start"] + ((f - d["start"]) // step) * step
        motion = opts.get("Motion Blur", {})
        n = max(
            1,
            min(
                3 if preview else 32, round(motion.get("samples", d.get("samples", 1)))
            ),
        )
        if n == 1:
            result = self.draw(d, p, f, w, h, s, preview)
        else:
            acc = np.zeros((h, w, 4), "f")
            for u in np.linspace(max(d["start"], f - motion.get("shutter", 0.5)), f, n):
                cv.accumulate(self.draw(d, p, float(u), w, h, s, preview), acc)
            result = cv.convertScaleAbs(acc, alpha=1 / n)
        if "Echo Keyframes" in opts:
            echo = opts["Echo Keyframes"]
            for i in range(1, round(echo["copies"]) + 1):
                prev = f - i * echo["interval"]
                if prev < d["start"]:
                    break
                ghost = self.draw(d, p, prev, w, h, s, preview)
                result = over(
                    result, cv.convertScaleAbs(ghost, alpha=echo["decay"] ** i)
                )
        self.backdrop = None
        return result

    def draw(self, d, p, f, w, h, s, preview, target=None):
        t = f - d["start"] + d["offset"]

        def v(k):
            _, lo, hi = PROPS[k]
            return min(hi, max(lo, value(d, k, t)))

        a = np.zeros((h, w, 4), "u1") if target is None else target
        kind = d["kind"]
        z = v("scale") / 100
        if z <= 0:
            return a
        if kind in ("Video", "Image"):
            src = self.media.read(
                d, t / p["fps"], max(1, int(w * z)), max(1, int(h * z)), preview
            )
            self.sizes[d["path"]] = (src.width(), src.height())
            if d["path"] in self.thumb_requests:
                self.thumbs[d["path"]] = src.scaled(
                    96, 54, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                self.thumb_requests.discard(d["path"])
            fit = min(p["w"] / src.width(), p["h"] / src.height())
            W, H = src.width() * fit, src.height() * fit
        else:
            W, H = v("width"), v("height")
        rect = QRectF(-W / 2, -H / 2, W, H)
        opacity = v("opacity") / 100
        if v("fadeIn"):
            opacity *= max(
                0, min(1, (t - d.get("fadeOrigin", d["offset"])) / v("fadeIn"))
            )
        if v("fadeOut"):
            opacity *= max(
                0,
                min(
                    1,
                    (d.get("fadeLimit", d["offset"] + d["end"] - 1 - d["start"]) - t)
                    / v("fadeOut"),
                ),
            )
        surface = image(a)
        painter = QPainter(surface)
        try:
            q = painter
            if target is not None:
                q.setOpacity(opacity)
            q.setRenderHints(
                QPainter.Antialiasing
                | QPainter.SmoothPixmapTransform
                | QPainter.TextAntialiasing
            )
            q.translate(w / 2 + s * v("x"), h / 2 + s * v("y"))
            q.rotate(v("rotation"))
            q.scale(s * z, s * z)
            if d["mask"] != "None":
                clip = QPainterPath()
                if d["mask"] == "Ellipse":
                    clip.addEllipse(rect)
                elif d["mask"] == "Diamond":
                    clip.addPolygon(
                        QPolygonF(
                            [
                                QPointF(0, -H / 2),
                                QPointF(W / 2, 0),
                                QPointF(0, H / 2),
                                QPointF(-W / 2, 0),
                            ]
                        )
                    )
                else:
                    clip.addRoundedRect(rect, W * 0.14, H * 0.14)
                q.setClipPath(clip)
            color = QColor(d["color"])
            brush = QBrush(color)
            if d["gradient"] != "Solid":
                g = (
                    QRadialGradient(0, 0, max(W, H) / 2)
                    if d["gradient"] == "Radial"
                    else QLinearGradient(rect.topLeft(), rect.bottomRight())
                )
                g.setColorAt(0, color)
                g.setColorAt(1, QColor(d["color2"]))
                brush = QBrush(g)
            q.setBrush(brush)
            q.setPen(
                QPen(QColor(d["color2"]), v("stroke")) if v("stroke") else Qt.NoPen
            )
            if kind in ("Video", "Image"):
                q.drawImage(rect, src)
            elif kind == "Rectangle":
                q.drawRect(rect)
            elif kind == "Ellipse":
                q.drawEllipse(rect)
            elif kind in ("Star", "Triangle", "Hexagon"):
                count = {"Star": 5, "Triangle": 3, "Hexagon": 6}[kind]
                points = poly(
                    count, 0.44 if kind == "Star" else math.cos(math.pi / count)
                )
                q.drawPolygon(
                    QPolygonF(
                        [QPointF(pt.x() * W / 2, pt.y() * H / 2) for pt in points]
                    )
                )
            elif kind == "Text":
                q.drawPath(text_path(d, t, p["fps"]))
            elif kind in ("Vector", "Drawing"):
                path = drawing_path(d, t)
                if kind == "Drawing" or not d.get("closed") or not d.get("filled"):
                    q.setBrush(Qt.NoBrush)
                    q.setPen(
                        QPen(
                            brush,
                            max(1, v("stroke")),
                            Qt.SolidLine,
                            Qt.RoundCap,
                            Qt.RoundJoin,
                        )
                    )
                settings = options(d, t).get("Stroke Taper")
                if settings:
                    from art import taper

                    if kind == "Vector" and d.get("closed") and d.get("filled"):
                        q.fillPath(path, brush)
                    taper(q, path, max(1, v("stroke")), brush, settings)
                else:
                    q.drawPath(path)
            else:
                raise ValueError(kind)
        finally:
            painter.end()
        if target is not None:
            return a
        token = clock.set(
            (
                (f - d["start"]) / p["fps"],
                (d["end"] - d["start"] - 1) / p["fps"],
                getattr(self, "backdrop", None),
            )
        )
        try:
            a = run(a, d["fx"], t, s)
        finally:
            clock.reset(token)
        if opacity < 1:
            import cv2

            a = cv2.convertScaleAbs(a, alpha=opacity)
        return a
