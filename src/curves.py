"""Interactive interpolation editor with draggable cubic handles."""

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from model import CURVES, ease


class Graph(QWidget):
    changed = Signal()

    def __init__(self, curve, handles):
        super().__init__()
        self.mode = curve
        self.handles = list(handles)
        self.active = None
        self.setMinimumSize(400, 290)
        self.setCursor(Qt.OpenHandCursor)
        self.cursor_t = 0.5

    def pt(self, x, y):
        return QPointF(
            22 + x * (self.width() - 44), self.height() * 0.8 - y * self.height() * 0.6
        )

    def handle_point(self, i):
        pt = self.pt(*self.handles[i : i + 2])
        pt.setY(max(17, min(self.height() - 17, pt.y())))
        return pt

    def paintEvent(self, event):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.fillRect(self.rect(), QColor("#101115"))
        for j in range(11):
            u = j / 10
            q.setPen(QColor("#4a4a4c" if j % 5 == 0 else "#29292b"))
            q.drawLine(self.pt(0, u), self.pt(1, u))
            q.drawLine(self.pt(u, 0), self.pt(u, 1))
        if self.mode == "Bezier":
            for i in (0, 1):
                pt = self.handle_point(2 * i)
                q.setPen(QPen(QColor("#b7b7bc"), 1.5))
                q.drawLine(self.pt(i, i), pt)
                q.setBrush(QColor("#b7b7bc"))
                q.drawEllipse(pt, 4, 4)
        q.setBrush(Qt.NoBrush)
        path = QPainterPath(self.pt(0, 0))
        for i in range(1, 201):
            t = i / 200
            path.lineTo(self.pt(t, ease(t, self.mode, self.handles) if i < 200 else 1))
        q.setPen(QPen(QColor("#ffffff"), 2.5))
        q.drawPath(path)
        q.setPen(QPen(QColor("#858589"), 1, Qt.DashLine))
        q.drawLine(self.pt(self.cursor_t, 0), self.pt(self.cursor_t, 1))
        if self.mode == "Bezier":
            for i in [0, 2]:
                u, v = self.handles[i : i + 2]
                pt = self.pt(u, v)
                pt.setY(max(17, min(self.height() - 17, pt.y())))
                q.setBrush(QColor("#ffffff"))
                q.setPen(QPen(QColor("#101113"), 2))
                q.drawEllipse(pt, 16, 16)
                q.setBrush(QColor("#222226"))
                q.drawEllipse(pt, 3, 3)
        q.end()

    def mousePressEvent(self, e):
        if self.mode != "Bezier":
            self.mode = "Bezier"
            self.handles = [0.25, 0.25, 0.75, 0.75]
        self.setCursor(Qt.ClosedHandCursor)
        self.active = min(
            [0, 2],
            key=lambda i: (self.handle_point(i) - e.position()).manhattanLength(),
        )
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.active is None:
            return
        pos = e.position()
        x = (pos.x() - 22) / (self.width() - 44)
        y = (0.8 - pos.y() / self.height()) / 0.6
        self.handles[self.active : self.active + 2] = [
            max(0, min(1, x)),
            max(-2, min(3, y)),
        ]
        self.changed.emit()
        self.update()

    def mouseReleaseEvent(self, e):
        self.active = None
        self.setCursor(Qt.OpenHandCursor)


def edit(parent, preferred=None):
    parent.stop()
    dlg = QDialog(parent)
    dlg.setWindowTitle("Motion curve")
    dlg.resize(580, 485)
    box = QVBoxLayout(dlg)
    segments = QComboBox()
    targets = []
    d = parent.selected()
    t = parent.local()
    best = None
    if d:
        for i, obj in enumerate([d, *d["fx"]]):
            for prop, keys in obj["keys"].items():
                for left, right in zip(keys, keys[1:]):
                    start = left[0] - d["offset"] + d["start"]
                    end = right[0] - d["offset"] + d["start"]
                    if end < d["start"] or start >= d["end"]:
                        continue
                    label = f"{obj.get('type', 'Layer')}  /  {prop}     •     {start} → {end} frames"
                    segments.addItem(label)
                    score = (
                        0
                        if preferred and preferred[0] is obj and preferred[1] == prop
                        else 1,
                        0 if left[0] <= t < right[0] else 1,
                        abs(t - left[0]),
                        len(targets),
                    )
                    if best is None or score < best:
                        best = score
                    targets.append((left, right))
    segments.addItem("Default for new keyframes")
    targets.append(None)
    segments.setCurrentIndex(
        best[-1] if best and (not preferred or best[0] == 0) else len(targets) - 1
    )
    box.addWidget(segments)
    graph = Graph("Bezier", parent.handles)
    box.addWidget(graph)
    presets = QHBoxLayout()
    select = QComboBox()
    select.addItems(CURVES)
    presets.addWidget(select)
    spins = []
    coords = QHBoxLayout()
    for i, title in enumerate(["X1", "Y1", "X2", "Y2"]):
        sp = QDoubleSpinBox()
        sp.setDecimals(3)
        sp.setRange(-10, 10) if i % 2 else sp.setRange(0, 1)
        sp.setSingleStep(0.05)
        coords.addWidget(QLabel(title))
        coords.addWidget(sp)
        spins.append(sp)

    def sync():
        select.blockSignals(True)
        select.setCurrentText(graph.mode)
        select.blockSignals(False)
        for sp, v in zip(spins, graph.handles):
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)
        graph.update()

    def preset(points):
        graph.handles = list(points)
        graph.mode = "Bezier"
        sync()

    def choose():
        pair = targets[segments.currentIndex()]
        if pair:
            left, right = pair
            graph.cursor_t = max(0, min(1, (t - left[0]) / (right[0] - left[0])))
            graph.mode = left[2]
            graph.handles = list(left[3]) if len(left) > 3 else [0.25, 0.25, 0.75, 0.75]
            if graph.mode == "Linear":
                preset([0.25, 0.25, 0.75, 0.75])
            elif graph.mode == "Ease in":
                preset([1 / 3, 0, 2 / 3, 1 / 3])
            elif graph.mode == "Ease out":
                preset([1 / 3, 2 / 3, 2 / 3, 1])
            elif graph.mode == "Smooth":
                preset([1 / 3, 0, 2 / 3, 1])
        else:
            preset(parent.handles)
        sync()

    def set_mode(mode):
        graph.mode = mode
        graph.update()

    select.currentTextChanged.connect(set_mode)
    for name, points in [
        ("Straight", [0.25, 0.25, 0.75, 0.75]),
        ("Ease in", [0.42, 0, 1, 1]),
        ("Ease out", [0, 0, 0.58, 1]),
        ("S curve", [0.65, 0, 0.35, 1]),
        ("Overshoot", [0.2, 1.35, 0.55, 1]),
    ]:
        b = QPushButton(name)
        b.clicked.connect(lambda checked=False, h=points: preset(h))
        presets.addWidget(b)
    graph.changed.connect(sync)
    for sp in spins:
        sp.valueChanged.connect(lambda _: preset([x.value() for x in spins]))
    segments.currentIndexChanged.connect(choose)
    choose()
    box.addLayout(presets)
    box.addLayout(coords)
    box.addWidget(
        QLabel(
            "Drag the white circles to adjust timing. The dotted line follows the playhead."
            if len(targets) > 1
            else "Add two keys on one property to edit a segment. This sets future easing."
        )
    )
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    box.addWidget(buttons)
    if dlg.exec():
        pair = targets[segments.currentIndex()]
        if pair:
            parent.record()
            pair[0][2:] = [graph.mode, list(graph.handles)]
            parent.refresh(False)
        parent.curve.setCurrentText(graph.mode)
        parent.handles = list(graph.handles)
