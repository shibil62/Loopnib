"""Composition markers. Capture playback frame without interrupting audio."""

import bisect
import time

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPen, QPolygon
from PySide6.QtWidgets import QInputDialog

from context_menu import ContextMenu


class Markers:
    def toggle_marker(self, frame=None):
        if frame is None:
            frame = (
                int((time.monotonic() - self.start_time) * self.p["fps"])
                if self.playing
                else self.f
            )
        frame = max(0, min(self.p["frames"] - 1, frame))
        points = self.p.get("markers", [])
        i = bisect.bisect_left(points, [frame])
        if i < len(points) and points[i][0] == frame:
            if self.playing:
                return
            new = points[:i] + points[i + 1 :]
            verb = "Removed"
        else:
            new = points[:i] + [[frame, ""]] + points[i:]
            verb = "Added"
        self.write_markers(new)
        self.statusBar().showMessage(f"{verb} marker at frame {frame}", 1800)

    def write_markers(self, points):
        self.past.append(({"markerHistory": self.p.get("markers", [])}, self.idx))
        del self.past[:-100]
        self.future.clear()
        self.p["markers"] = points
        self.mark()
        self.timeline.viewport().update()

    def jump_marker(self, direction):
        points = self.p.get("markers", [])
        i = (
            bisect.bisect_left(points, [self.f + 1])
            if direction > 0
            else bisect.bisect_left(points, [self.f]) - 1
        )
        if 0 <= i < len(points):
            self.step_to(points[i][0])
            tl = self.timeline
            x = tl.ox() + self.f * tl.zoom
            if not tl.gutter <= x < tl.viewport().width():
                tl.horizontalScrollBar().setValue(
                    round(self.f * tl.zoom - tl.viewport().width() / 3)
                )
        else:
            self.statusBar().showMessage("No more markers in this direction", 1800)


def paint_markers(tl, q, W, H):
    points = tl.win.p.get("markers", [])
    if not points:
        return
    first = bisect.bisect_left(points, [tl.frameAt(tl.gutter) - 1])
    q.save()
    q.setClipRect(tl.gutter, 0, W - tl.gutter, H)
    last = -100
    for i in range(first, len(points)):
        f, label = points[i]
        x = round(tl.ox() + f * tl.zoom)
        if x > W + 5:
            break
        if x - last < 3:
            continue
        last = x
        q.setPen(QPen(QColor(243, 185, 95, 120), 1, Qt.DashLine))
        q.drawLine(x, tl.ruler, x, H)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor("#efba70"))
        q.drawPolygon(QPolygon([QPoint(x - 5, 20), QPoint(x + 5, 20), QPoint(x, 28)]))
    q.restore()


def near(tl, x):
    points = tl.win.p.get("markers", [])
    i = bisect.bisect_left(points, [tl.frameAt(x)])
    pair = min(
        points[max(i - 1, 0) : i + 1],
        key=lambda m: abs(tl.ox() + m[0] * tl.zoom - x),
        default=None,
    )
    return pair if pair and abs(tl.ox() + pair[0] * tl.zoom - x) <= 6 else None


def menu(tl, e):
    w = tl.win
    x = e.position().x()
    pair = near(tl, x)
    f = pair[0] if pair else min(w.p["frames"] - 1, max(0, tl.frameAt(x)))
    popup = ContextMenu(tl)
    popup.addAction(
        ("Remove" if pair else "Add") + f" marker at frame {f}",
        lambda: w.toggle_marker(f),
    )
    if pair:

        def rename():
            name, ok = QInputDialog.getText(
                tl, "Marker name", f"Frame {f}", text=pair[1]
            )
            if ok:
                w.write_markers(
                    [[f, name[:100]] if m == pair else m for m in w.p["markers"]]
                )

        popup.addAction("Rename marker…", rename)
    popup.addSeparator()
    popup.addAction("Previous marker", lambda: w.jump_marker(-1))
    popup.addAction("Next marker", lambda: w.jump_marker(1))
    popup.addSeparator()
    popup.addAction("Fit to last layer\tCtrl+Alt+End", lambda: w.fit_end())
    popup.addAction("End project at playhead…\tCtrl+Shift+End", w.end_here).setEnabled(
        w.f > 0
    )
    popup.setAttribute(Qt.WA_DeleteOnClose)
    popup.popup(e.globalPosition().toPoint())
    tl.popup = popup
