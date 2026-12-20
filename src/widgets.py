import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import QAbstractScrollArea, QWidget

import markers
from art import drawing_path, text_path
from icons import icon
from model import value
from render import poly


def length(v):
    return math.hypot(v.x(), v.y())


class Stage(QWidget):
    """Project coordinates are centered. Handles always stay in screen pixels."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.img = None
        self.drag = None
        self.pinned = None
        self.pen_layer = None
        self.node_index = None
        self.setMinimumSize(200, 120)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setToolTip(
            "Drag to move • Corners resize • Round handle rotates • Alt + click cycles stacked layers"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.win.playing and not self.win.closing and self.win.p["layers"]:
            self.win.detail_timer.start(180)

    def box(self):
        p = self.win.p
        s = min((self.width() - 54) / p["w"], (self.height() - 70) / p["h"])
        return QRectF(
            (self.width() - s * p["w"]) / 2,
            (self.height() - s * p["h"]) / 2,
            p["w"] * s,
            p["h"] * s,
        ), s

    def active(self, d):
        return (
            d
            and d["kind"] != "Audio"
            and d["visible"]
            and d["start"] <= self.win.f < d["end"]
        )

    def geometry_for(self, d):
        w = self.win
        p = w.p
        t = w.f - d["start"] + d["offset"]

        def v(k):
            return value(d, k, t)

        r, s = self.box()
        trans = QTransform()
        center = r.center() + QPointF(v("x") * s, v("y") * s)
        trans.translate(center.x(), center.y())
        trans.rotate(v("rotation"))
        scale = s * max(0.0001, v("scale") / 100)
        trans.scale(scale, scale)
        W, H = v("width"), v("height")
        k = d["kind"]
        if k in ("Image", "Video"):
            width, height = w.media_sizes.get(
                d["path"], d.get("sourceSize", (p["w"], p["h"]))
            )
            fit = min(p["w"] / max(1, width), p["h"] / max(1, height))
            W, H = width * fit, height * fit
        rect = QRectF(-W / 2, -H / 2, W, H)
        path = QPainterPath()
        if k == "Text":
            rect = text_path(d, t, p["fps"]).boundingRect()
            path.addRect(rect)
        elif k in ("Drawing", "Vector"):
            path = drawing_path(d, t)
            pen = QPainterPathStroker()
            pen.setWidth(max(10 / scale, v("stroke")))
            stroke = pen.createStroke(path)
            path = (
                stroke.united(path) if d.get("closed") and d.get("filled") else stroke
            )
            rect = path.boundingRect()
        elif k == "Ellipse":
            path.addEllipse(rect)
        elif k in ("Star", "Triangle", "Hexagon"):
            count = {"Star": 5, "Triangle": 3, "Hexagon": 6}[k]
            shape = poly(count, 0.44 if k == "Star" else math.cos(math.pi / count))
            path.addPolygon(
                QPolygonF([QPointF(pt.x() * W / 2, pt.y() * H / 2) for pt in shape])
            )
        else:
            path.addRect(rect)
        if d["mask"] != "None":
            mask = QPainterPath()
            region = QRectF(-W / 2, -H / 2, W, H)
            if d["mask"] == "Ellipse":
                mask.addEllipse(region)
            elif d["mask"] == "Diamond":
                mask.addPolygon(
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
                mask.addRoundedRect(region, W * 0.14, H * 0.14)
            path = path.intersected(mask)
        corners = [
            trans.map(pt)
            for pt in (
                rect.topLeft(),
                rect.topRight(),
                rect.bottomRight(),
                rect.bottomLeft(),
            )
        ]
        top = (corners[0] + corners[1]) / 2
        rot = top + (top - center) * (22 / max(1, length(top - center)))
        if not self.rect().adjusted(7, 7, -7, -7).contains(rot.toPoint()):
            rot = top - (top - center) * (22 / max(1, length(top - center)))
        return trans.map(path), corners, rot, center

    def handles(self, pos):
        d = self.win.selected()
        if not self.active(d):
            return None
        path, corners, rot, c = self.geometry_for(d)
        if path.isEmpty():
            return None
        if length(pos - rot) < 10:
            return "rotate"
        if any(length(pos - pt) < 10 for pt in corners):
            return "scale"

    def paintEvent(self, event):
        q = QPainter(self)
        q.fillRect(self.rect(), QColor("#101011"))
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r, s = self.box()
        if self.img is not None:
            q.drawImage(r, self.img)
        w = self.win
        if not w.p["layers"]:
            q.fillRect(r, QColor("#19191b"))
            q.setPen(QPen(QColor("#454549"), 1, Qt.DashLine))
            q.drawRect(r)
            x, y = int(r.center().x()), int(r.center().y())
            icon("import").paint(q, x - 13, y - 40, 26, 26)
            q.setPen(QColor("#efeff0"))
            q.drawText(r, Qt.AlignCenter, "Drop media or double-click to import")
            q.setPen(QColor("#a8a8ac"))
            q.drawText(r.translated(0, 22), Qt.AlignCenter, "Or add a layer below")
        d = w.selected()
        if self.active(d) and not w.playing:
            path, points, rot, c = self.geometry_for(d)
            if not path.isEmpty() and self.pen_layer is not d:
                for col, weight in [("#161618", 3), ("#f3f3f5", 1.25)]:
                    q.setPen(QPen(QColor(col), weight))
                    q.drawPolygon(QPolygonF(points))
                    q.drawLine((points[0] + points[1]) / 2, rot)
                q.setBrush(QColor("white"))
                q.setPen(QPen(QColor("#1c1c1c"), 1.1))
                for pt in points:
                    q.drawRoundedRect(QRectF(pt.x() - 4, pt.y() - 4, 8, 8), 1, 1)
                q.drawEllipse(rot, 5, 5)
                if self.drag and self.drag["mode"] == "move":
                    q.setPen(QPen(QColor("#bababc"), 1, Qt.DashLine))
                    if abs(c.x() - r.center().x()) < 1:
                        q.drawLine(QPointF(c.x(), r.top()), QPointF(c.x(), r.bottom()))
                    if abs(c.y() - r.center().y()) < 1:
                        q.drawLine(QPointF(r.left(), c.y()), QPointF(r.right(), c.y()))
        if (
            self.active(d)
            and d is self.pen_layer
            and not w.playing
            and d["kind"] == "Vector"
        ):
            tr = self.pen_transform(d)
            for i, (x, y, u, v) in enumerate(d["nodes"]):
                c = tr.map(QPointF(x, y))
                q.setPen(QPen(QColor("#111113"), 1))
                if u or v:
                    p1, p2 = (
                        tr.map(QPointF(x + u, y + v)),
                        tr.map(QPointF(x - u, y - v)),
                    )
                    q.setPen(QPen(QColor("#ffffff"), 1))
                    q.drawLine(p1, p2)
                    q.setBrush(QColor("#3e4043"))
                    for pt in [p1, p2]:
                        q.drawEllipse(pt, 4, 4)
                q.setPen(QPen(QColor("#151517"), 1))
                q.setBrush(QColor("#97ffe1" if i == self.node_index else "#ffffff"))
                q.drawEllipse(c, 5, 5)
        q.end()

    def pen_transform(self, d):
        r, s = self.box()
        t = self.win.local()
        tr = QTransform()
        tr.translate(
            r.center().x() + value(d, "x", t) * s, r.center().y() + value(d, "y", t) * s
        )
        tr.rotate(value(d, "rotation", t))
        z = s * max(0.001, value(d, "scale", t) / 100)
        tr.scale(z, z)
        return tr

    def vector_press(self, d, pos, e):
        w = self.win
        tr = self.pen_transform(d)
        local = tr.inverted()[0].map(pos)
        nodes = d["nodes"]
        for i, (x, y, u, v) in enumerate(nodes):
            for side in [0, 1, -1]:
                if length(pos - tr.map(QPointF(x + side * u, y + side * v))) <= 9:
                    self.node_index = i
                    if e.modifiers() & Qt.ControlModifier:
                        w.record()
                        nodes.pop(i)
                        if len(nodes) < 3:
                            d["closed"] = False
                        self.node_index = None
                        w.refresh()
                        return
                    self.drag = dict(
                        layer=d,
                        frame=w.f,
                        pos=pos,
                        mode="node",
                        side=side,
                        changed=False,
                    )
                    self.update()
                    return
        if not self.box()[0].contains(pos):
            return
        w.record()
        nodes.append([local.x(), local.y(), 0.0, 0.0])
        self.node_index = len(nodes) - 1
        self.drag = dict(layer=d, frame=w.f, pos=pos, mode="node", side=1, changed=True)
        w.refresh(False)
        self.update()

    def hits(self, pos):
        layers = self.win.p["layers"]
        return [
            i
            for i in reversed(range(len(layers)))
            if self.active(layers[i]) and self.geometry_for(layers[i])[0].contains(pos)
        ]

    def opaque(self, d, pos):
        thumb = self.win.thumbs.get(d["path"])
        if thumb is None or d["kind"] != "Image" or not thumb.hasAlphaChannel():
            return True
        _, points, _, _ = self.geometry_for(d)
        delta = pos - points[0]

        def index(edge, total):
            v = QPointF.dotProduct(edge, delta) / max(
                1e-9, QPointF.dotProduct(edge, edge)
            )
            return min(total - 1, max(0, int(v * total)))

        return (
            thumb.pixelColor(
                index(points[1] - points[0], thumb.width()),
                index(points[3] - points[0], thumb.height()),
            ).alpha()
            > 5
        )

    def begin(self, e, double=False):
        w = self.win
        w.stop()
        self.setFocus()
        pos = e.position()
        r, s = self.box()
        d = w.selected()
        if e.button() == Qt.RightButton:
            hits = [i for i in self.hits(pos) if self.opaque(w.p["layers"][i], pos)]
            if hits:
                w.layer_menu(
                    w.idx if w.idx in hits and d is self.pinned else hits[0],
                    e.globalPosition().toPoint(),
                )
            return
        if (
            self.active(d)
            and d is self.pen_layer
            and d["kind"] == "Vector"
            and not e.modifiers() & Qt.AltModifier
        ):
            self.vector_press(d, pos, e)
            return
        mode = self.handles(pos)
        if (
            self.active(d)
            and d["kind"] == "Drawing"
            and self.pen_layer is d
            and e.button() == Qt.LeftButton
            and not double
            and not (e.modifiers() & Qt.AltModifier)
        ):
            mode = "draw"
        if not mode:
            if not r.contains(pos):
                return
            hits = self.hits(pos)
            hits = [i for i in hits if self.opaque(w.p["layers"][i], pos)]
            if not hits:
                if double and not w.p["layers"]:
                    w.add_media()
                elif w.idx != -1:
                    w.idx = -1
                    self.pinned = None
                    w.refresh()
                return
            if e.modifiers() & Qt.AltModifier and w.idx in hits:
                i = hits[(hits.index(w.idx) + 1) % len(hits)]
                self.pinned = w.p["layers"][i]
            elif w.idx in hits and (double or self.pinned is d):
                i = w.idx
            else:
                i = hits[0]
                self.pinned = None
            if w.idx != i:
                w.idx = i
                w.timeline.reveal(i)
                w.refresh()
            d = w.selected()
            mode = "move"
        if not self.active(d):
            return
        _, _, _, c = self.geometry_for(d)
        self.drag = dict(
            layer=d,
            mode=mode,
            pos=pos,
            center=c,
            changed=False,
            frame=w.f,
            values={k: value(d, k, w.local()) for k in ("x", "y", "rotation", "scale")},
        )
        if mode == "draw":
            w.record()
            d["points"].append([])
            self.drag["changed"] = True
            self.mouseMoveEvent(e)
        self.setCursor(Qt.ClosedHandCursor if mode == "move" else Qt.CrossCursor)

    def mousePressEvent(self, e):
        self.begin(e)

    def mouseDoubleClickEvent(self, e):
        self.begin(e, True)

    def mouseMoveEvent(self, e):
        w = self.win
        pos = e.position()
        if not self.drag:
            mode = self.handles(pos)
            self.setCursor(
                Qt.SizeFDiagCursor
                if mode == "scale"
                else Qt.CrossCursor
                if mode
                else Qt.OpenHandCursor
                if self.hits(pos)
                else Qt.ArrowCursor
            )
            return
        drag = self.drag
        d = w.selected()
        if d is not drag["layer"] or drag["frame"] != w.f:
            self.drag = None
            return
        delta = pos - drag["pos"]
        if not drag["changed"]:
            if length(delta) < 2:
                return
            w.record()
            drag["changed"] = True
        r, s = self.box()
        if drag["mode"] == "node":
            node = d["nodes"][self.node_index]
            pt = self.pen_transform(d).inverted()[0].map(pos)
            side = drag["side"]
            if side:
                node[2:] = [(pt.x() - node[0]) * side, (pt.y() - node[1]) * side]
            else:
                node[:2] = [pt.x(), pt.y()]
            self.update()
            w.refresh(False)
            return
        vs = drag["values"]
        c = drag["center"]
        u = pos - c
        start = drag["pos"] - c
        mode = drag["mode"]
        if mode == "draw":
            a = math.radians(-vs["rotation"])
            z = max(0.001, vs["scale"] / 100) * s
            d["points"][-1].append(
                [
                    (math.cos(a) * u.x() - math.sin(a) * u.y()) / z,
                    (math.sin(a) * u.x() + math.cos(a) * u.y()) / z,
                ]
            )
        elif mode == "scale":
            w.assign(
                d, "scale", max(1, vs["scale"] * length(u) / max(1, length(start)))
            )
        elif mode == "rotate":
            a = math.degrees(
                math.atan2(u.y(), u.x()) - math.atan2(start.y(), start.x())
            )
            angle = vs["rotation"] + (a + 180) % 360 - 180
            if e.modifiers() & Qt.ShiftModifier:
                angle = round(angle / 15) * 15
            w.assign(d, "rotation", angle)
        else:
            if e.modifiers() & Qt.ShiftModifier:
                if abs(delta.x()) > abs(delta.y()):
                    delta.setY(0)
                else:
                    delta.setX(0)
            for k, change in [("x", delta.x()), ("y", delta.y())]:
                v = vs[k] + change / s
                if change and abs(v * s) < 3 and not e.modifiers() & Qt.ControlModifier:
                    v = 0
                if change or value(d, k, w.local()) != v:
                    w.assign(d, k, v)
        self.update()
        w.refresh(False)

    def mouseReleaseEvent(self, e):
        if self.drag and self.drag["changed"]:
            self.win.mark()
            self.win.refresh(False)
        self.drag = None
        self.unsetCursor()
        self.update()


class Timeline(QAbstractScrollArea):
    gutter = 166
    row = 37
    ruler = 28

    def __init__(self, win):
        super().__init__()
        self.win = win
        from waveforms import Waves

        self.waves = Waves(self)
        self.zoom = 5.0
        self.hover = -1
        self.viewport().setMouseTracking(True)
        self.drag = None
        self.setMinimumHeight(115)
        self.setToolTip(
            "Click ruler to seek • Drag clips or edges • Eye toggles visibility • Ctrl + wheel to zoom"
        )

    def sync(self):
        p = self.win.p
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        h.setPageStep(self.viewport().width() - self.gutter)
        h.setRange(0, max(0, int(self.zoom * p["frames"]) - h.pageStep() + 16))
        v.setSingleStep(self.row)
        h.setSingleStep(48)
        v.setPageStep(self.viewport().height() - self.ruler)
        v.setRange(0, max(0, self.row * len(p["layers"]) - v.pageStep()))
        self.viewport().update()

    def zoom_by(self, factor):
        h = self.horizontalScrollBar()
        if factor is None:
            self.zoom = max(
                0.00005,
                min(
                    50,
                    (self.viewport().width() - self.gutter - 18) / self.win.p["frames"],
                ),
            )
            self.sync()
            h.setValue(0)
            return
        x = self.win.f * self.zoom - h.value()
        self.zoom = max(0.00005, min(50, self.zoom * factor))
        self.sync()
        h.setValue(round(self.win.f * self.zoom - x))

    def reveal(self, i):
        v = self.verticalScrollBar()
        y = (len(self.win.p["layers"]) - 1 - i) * self.row
        if y < v.value():
            v.setValue(y)
        elif y + self.row > v.value() + v.pageStep():
            v.setValue(y + self.row - v.pageStep())

    def resizeEvent(self, e):
        self.sync()

    def ox(self):
        return self.gutter - self.horizontalScrollBar().value()

    def frameAt(self, x):
        return round((x - self.ox()) / self.zoom)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            x = e.position().x()
            f = self.frameAt(x)
            self.zoom = max(
                0.05, min(50, self.zoom * (1.25 if e.angleDelta().y() > 0 else 0.8))
            )
            self.sync()
            self.horizontalScrollBar().setValue(round(self.gutter + f * self.zoom - x))
        else:
            horizontal = (
                e.modifiers() & Qt.ShiftModifier
                or abs(e.angleDelta().x()) > abs(e.angleDelta().y())
                or not self.verticalScrollBar().maximum()
            )
            bar = self.horizontalScrollBar() if horizontal else self.verticalScrollBar()
            pixel = e.pixelDelta()
            angle = e.angleDelta()
            delta = (
                (pixel.x() if horizontal else 0)
                or pixel.y()
                or ((angle.x() if horizontal else 0) or angle.y())
                * bar.singleStep()
                * 3
                / 120
            )
            bar.setValue(bar.value() - round(delta))
            e.accept()

    def paintEvent(self, e):
        q = QPainter(self.viewport())
        win = self.win
        p = win.p
        W, H = self.viewport().width(), self.viewport().height()
        q.fillRect(0, 0, W, H, QColor("#171719"))
        x0 = self.ox()
        q.setClipRect(self.gutter, 0, W, H)
        step = max(1, round(68 / self.zoom / p["fps"])) * p["fps"]
        if self.zoom > 10:
            step = 10
        start = max(0, self.frameAt(self.gutter) // step * step)
        for f in range(start, min(p["frames"] + 1, self.frameAt(W) + 1), step):
            x = round(x0 + f * self.zoom)
            q.setPen(QColor("#2b2b2e"))
            q.drawLine(x, 0, x, H)
            q.setPen(QColor("#adadb2"))
            q.drawText(x + 5, 19, f"{f // p['fps']:02d}s {f % p['fps']:02d}")
        oy = self.verticalScrollBar().value()
        q.setClipRect(0, self.ruler, W, H)
        for row in range(
            oy // self.row, min(len(p["layers"]), (oy + H) // self.row + 1)
        ):
            i = len(p["layers"]) - 1 - row
            d = p["layers"][i]
            y = self.ruler + row * self.row - oy
            sel = i == win.idx
            q.fillRect(
                0,
                y,
                self.gutter,
                self.row - 1,
                QColor(
                    "#454549" if sel else "#323235" if i == self.hover else "#232325"
                ),
            )
            icon(
                "eye" if d["visible"] else "off",
                "#ddddde" if d["visible"] else "#858589",
            ).paint(q, 7, y + 10, 17, 17)
            icon(d["kind"], "#e5e5e7" if sel else "#ababaf").paint(
                q, 31, y + 10, 17, 17
            )
            q.setPen(QColor("#f3f3f5" if sel else "#ceced0"))
            q.drawText(
                55,
                y + 23,
                q.fontMetrics().elidedText(d["name"], Qt.ElideRight, self.gutter - 62),
            )
            x = x0 + self.zoom * d["start"]
            width = self.zoom * (d["end"] - d["start"])
            q.save()
            q.setClipRect(self.gutter, self.ruler, W, H)
            q.setBrush(
                QColor(
                    ("#636368" if sel else "#4a4a50" if i == self.hover else "#39393e")
                    if d["visible"]
                    else "#252528"
                )
            )
            if d["visible"] and d["kind"] in ("Video", "Audio"):
                q.setBrush(
                    QColor(
                        ("#34685f" if sel else "#234a44")
                        if d["kind"] == "Audio"
                        else ("#425e83" if sel else "#2d415e")
                    )
                )
            q.setPen(QPen(QColor("#f8f8f9"), 1.5) if sel else Qt.NoPen)
            left = max(self.gutter - 3, x)
            right = min(W + 3, x + width)
            if left < right:
                q.drawRoundedRect(
                    QRectF(left + 1, y + 2, max(1, right - left - 2), self.row - 5),
                    4,
                    4,
                )
                if sel and right - left > 18:
                    for xx in (x + 5, x + width - 5):
                        q.drawLine(QPointF(xx, y + 11), QPointF(xx, y + 23))
                q.setPen(QColor("#ffffff" if sel else "#d0d0d4"))
                label = (
                    ("Muted · " if d.get("muted") else "")
                    + d["name"]
                    + "   ·   "
                    + str(d["end"] - d["start"])
                    + " f"
                )
                padding = 11
                if d["audio"] and d["visible"]:
                    self.waves.draw(q, d, x, left, right, y, self.zoom, p["fps"])
                if (
                    d["kind"] != "Audio"
                    and d["path"] in win.thumbs
                    and right - left > 78
                ):
                    thumb = win.thumbs[d["path"]]
                    tw = thumb.width() / 2
                    th = thumb.height() / 2
                    q.drawImage(QRectF(left + 10, y + 17 - th / 2, tw, th), thumb)
                    padding = tw + 16
                if right - left > padding + 18:
                    text_width = int(right - left - padding - 9)
                    q.drawText(
                        QRectF(left + padding, y + 4, text_width, 21),
                        Qt.AlignLeft,
                        q.fontMetrics().elidedText(label, Qt.ElideRight, text_width),
                    )
                for obj in [d, *d["fx"]]:
                    for keys in obj["keys"].values():
                        for k in keys:
                            a = x + (k[0] - d["offset"]) * self.zoom
                            if left <= a <= right:
                                icon("active").paint(q, round(a) - 5, y + 21, 11, 11)
            q.restore()
        q.setClipping(False)
        q.setPen(QColor("#bdbdc2"))
        markers.paint_markers(self, q, W, H)
        q.drawText(12, 19, "LAYERS    /    " + str(len(p["layers"])))
        x = round(x0 + win.f * self.zoom)
        if self.gutter <= x <= W:
            q.setPen(QPen(QColor("#ffffff"), 2))
            q.drawLine(x, 0, x, H)
            q.fillRect(x - 5, 0, 11, 7, QColor("#ffffff"))
        q.end()

    def mousePressEvent(self, e):
        w = self.win
        w.stop()
        x, y = e.position().toTuple()
        if y < self.ruler:
            if x < self.gutter:
                return
            if e.button() == Qt.RightButton:
                markers.menu(self, e)
                return
            point = markers.near(self, x)
            if point and y >= 18:
                w.seek(point[0])
                return
            self.drag = ("seek",)
            self.mouseMoveEvent(e)
            return
        i = (
            len(w.p["layers"])
            - 1
            - int((y - self.ruler + self.verticalScrollBar().value()) // self.row)
        )
        if i < 0:
            return
        if e.button() == Qt.RightButton:
            self.drag = None
            w.layer_menu(i, e.globalPosition().toPoint())
            return
        w.idx = i
        d = w.selected()
        w.stage.pinned = d
        if x >= 28 and not d["start"] <= w.f < d["end"]:
            w.f = d["start"]
        if x < 28:
            w.record()
            d["visible"] = not d["visible"]
        elif x < self.gutter:
            self.drag = ("order", i)
            self.changed = False
        elif x >= self.gutter:
            f = self.frameAt(x)
            l, r = d["start"], d["end"]
            if l <= f <= r:
                mode = (
                    "left"
                    if abs(f - l) * self.zoom <= 5
                    else "right"
                    if abs(f - r) * self.zoom <= 5
                    else "move"
                )
                self.drag = mode, f, l, r, d["offset"], w.p["frames"]
                self.changed = False
            else:
                w.f = max(0, min(w.p["frames"] - 1, f))
        w.refresh()

    def mouseMoveEvent(self, e):
        if not self.drag:
            x, y = e.position().toTuple()
            if y < self.ruler:
                point = markers.near(self, x)
                self.viewport().setToolTip(
                    ("Frame " + str(point[0]) + "   " + point[1])
                    if point
                    else "M adds a beat marker • Right click to edit"
                )
            else:
                self.viewport().setToolTip("")
            layers = self.win.p["layers"]
            i = (
                len(layers)
                - 1
                - int((y - self.ruler + self.verticalScrollBar().value()) // self.row)
            )
            self.hover = i if y >= self.ruler and 0 <= i < len(layers) else -1
            cursor = Qt.ArrowCursor
            if y < self.ruler:
                cursor = Qt.PointingHandCursor
            elif self.hover >= 0:
                d = layers[i]
                if x < 28:
                    cursor = Qt.PointingHandCursor
                elif x < self.gutter:
                    cursor = Qt.SizeVerCursor
                elif (
                    min(abs(x - self.ox() - d[k] * self.zoom) for k in ["start", "end"])
                    <= 5
                ):
                    cursor = Qt.SizeHorCursor
                elif d["start"] <= self.frameAt(x) < d["end"]:
                    cursor = Qt.OpenHandCursor
            self.viewport().setCursor(cursor)
            self.viewport().update()
            return
        w = self.win
        f = self.frameAt(e.position().x())
        if self.drag[0] == "seek":
            w.seek(f)
            return
        if self.drag[0] == "order":
            layers = w.p["layers"]
            i = (
                len(layers)
                - 1
                - int(
                    (e.position().y() - self.ruler + self.verticalScrollBar().value())
                    // self.row
                )
            )
            if 0 <= i < len(layers) and i != w.idx:
                if not self.changed:
                    w.record()
                self.changed = True
                layers.insert(i, layers.pop(w.idx))
                w.idx = i
                w.refresh(False)
            return
        mode, origin, l, r, offset, duration = self.drag
        delta = f - origin
        if not delta and not self.changed:
            return
        if not self.changed:
            w.record()
        self.changed = True
        d = w.selected()
        if mode == "left":
            a = max(0, l - offset if d["path"] else 0, min(r - 1, l + delta))
            d.update(start=a, offset=offset + a - l)
        elif mode == "right":
            d["end"] = max(l + 1, min(10000000, r + delta))
            w.p["frames"] = max(duration, d["end"])
        else:
            delta = max(-l, min(10000000 - r, delta))
            w.p["frames"] = max(duration, r + delta)
            d.update(start=l + delta, end=r + delta)
        w.refresh(False)

    def leaveEvent(self, e):
        self.hover = -1
        self.viewport().update()
        super().leaveEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)
        if self.drag and self.drag[0] == "move":
            self.win.seek(
                min(
                    self.win.selected()["end"] - 1,
                    max(self.win.selected()["start"], self.frameAt(e.position().x())),
                )
            )

    def mouseReleaseEvent(self, e):
        if self.drag and self.drag[0] != "seek" and self.changed:
            self.win.mark()
            if self.drag[0] in ("move", "right"):
                self.win.fit_end(self.drag[3])
            d = self.win.selected()
            if not d["start"] <= self.win.f < d["end"]:
                self.win.seek(d["start"])
        self.drag = None
        self.win.refresh()
