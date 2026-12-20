"""Loopnib desktop host."""

import copy
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from icons import icon, symbol
from inspector import Inspector, button, combo, row
from media import CACHE, generate_proxy, inspect
from model import CURVES, layer, load, project, save, split
from output import export, play_audio
from render import Renderer, image
from widgets import Stage, Timeline

ROOT = Path(__file__).resolve().parents[1]
RECOVERY = CACHE / "recovery.mforge"


from actions import Actions
from handbook import show_guide
from markers import Markers
from preview import FrameCache, paused_scale, scale_for
from workspace import WheelGuard, projects, remember


class Editor(QMainWindow, Inspector, Actions, Markers):
    ready = Signal(object, float, str, object)
    finished = Signal(str)
    progress = Signal(int)
    notice = Signal(str)

    def __init__(self, p=None):
        super().__init__()
        self.resize(1230, 790)
        self.setWindowIcon(icon("mark"))
        self.media_sizes = {}
        self.thumbs = {}
        self.track_tools = {}
        self.setMinimumSize(940, 580)
        self.setAcceptDrops(True)
        self.setStyleSheet(
            (ROOT / "resources/dark.qss")
            .read_text()
            .replace("__ASSETS__", (ROOT / "resources").as_posix())
        )
        self.closing = False
        self.p = p or project()
        self.idx = len(self.p["layers"]) - 1
        self.path = None
        self.f = 0
        self.past = []
        self.future = []
        self.dirty = False
        self.playing = False
        self.busy = False
        self.pending = False
        self.working = False
        self.renderer = None
        self.cache = FrameCache()
        self.adaptive = 0.5
        self.fast_frames = 0
        self.handles = [0.25, 0.1, 0.25, 1.0]
        self.preview = ThreadPoolExecutor(1)
        self.jobs = ThreadPoolExecutor(1)
        self.audio = ThreadPoolExecutor(1)
        self.stop_audio = threading.Event()
        self.cancel = threading.Event()
        self.detail_timer = QTimer(self)
        self.detail_timer.setSingleShot(True)
        self.detail_timer.timeout.connect(self.refine)
        self.preview_revision = 0
        self.detail_visible = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.autosave = QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.timeout.connect(self.recover_save)
        self.ready.connect(self.show_frame)
        self.finished.connect(self.done)
        self.progress.connect(self.set_progress)
        self.notice.connect(lambda msg: self.statusBar().showMessage(msg, 8000))
        from updates import Updates

        self.updates = Updates(self)
        QTimer.singleShot(4500, self, lambda: self.updates.check())
        self.guard = WheelGuard(self)
        self.build()
        self.guard.bind(self)
        self.refresh()

    def build(self):
        def action(label, shortcut, fn):
            a = QAction(label, self)
            a.setShortcut(shortcut)
            a.triggered.connect(lambda checked=False: fn())
            self.addAction(a)

        for name, key, fn in [
            ("Previous marker", "Ctrl+Left", lambda: self.jump_marker(-1)),
            ("Next marker", "Ctrl+Right", lambda: self.jump_marker(1)),
            ("End project at playhead", "Ctrl+Shift+End", self.end_here),
            ("Fit to layers", "Ctrl+Alt+End", self.fit_end),
            ("Trim left", "Alt+[", lambda: self.clip_command("trimLeft")),
            ("Trim right", "Alt+]", lambda: self.clip_command("trimRight")),
            ("Move to playhead", "Alt+M", lambda: self.clip_command("place")),
            ("Projects", "Ctrl+Shift+O", lambda: projects(self)),
            ("About", "F1", self.about),
            ("User guide", "Shift+F1", lambda: show_guide(self)),
            ("Rename", "F2", self.rename_layer),
            ("Add effect", "Ctrl+F", self.add_effect),
            ("Curve", "Ctrl+G", self.control_points),
            ("Copy stack", "Ctrl+Alt+C", self.copy_fx),
            ("Paste stack", "Ctrl+Alt+V", self.paste_fx),
            ("Add text", "Ctrl+T", lambda: self.new_kind("Text")),
            ("Freehand", "Ctrl+Shift+D", lambda: self.new_kind("Drawing")),
            ("Vector", "Ctrl+Shift+V", lambda: self.new_kind("Vector")),
            ("Import XML", "Ctrl+Shift+I", self.xml_file),
            (
                "Finish path",
                "Escape",
                lambda: self.toggle_pen() if self.stage.pen_layer is not None else None,
            ),
            ("Save", "Ctrl+S", self.write),
            ("Save As", "Ctrl+Shift+S", lambda: self.write(True)),
            ("Open", "Ctrl+O", self.open_file),
            ("New", "Ctrl+N", lambda: self.settings(True)),
            ("Import", "Ctrl+I", self.add_media),
            ("Undo", "Ctrl+Z", lambda: self.history(False)),
            ("Redo", "Ctrl+Y", lambda: self.history(True)),
            ("Duplicate", "Ctrl+D", self.duplicate),
            ("Split", "Ctrl+K", self.cut),
            ("Play", "Space", self.play),
            ("Delete", "Delete", self.delete),
            ("Back", "Left", lambda: self.step_to(self.f - 1)),
            ("Next", "Right", lambda: self.step_to(self.f + 1)),
            ("Export", "Ctrl+E", self.render_file),
            ("Start", "Home", lambda: self.seek(0)),
            ("Prev key", "[", lambda: self.jump(-1)),
            ("Next key", "]", lambda: self.jump(1)),
        ]:
            action(name, key, fn)

        def tool(name, label, fn, compact=True):
            b = symbol(button(label, fn), name, label, compact)
            if name in (
                "trimLeft",
                "trimRight",
                "place",
                "cut",
                "copy",
                "up",
                "down",
                "delete",
            ):
                self.track_tools[name] = b
            return b

        def sep():
            line = QLabel()
            line.setFixedSize(1, 20)
            line.setStyleSheet("background:#404043")
            return line

        def spacer():
            from PySide6.QtWidgets import QSizePolicy

            space = QWidget()
            space.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            return space

        mark = QLabel()
        mark.setPixmap(icon("mark").pixmap(34, 34))
        brand = QLabel("loopnib")
        brand.setObjectName("brand")
        self.out = button("Export", self.render_file)
        symbol(self.out, "export", "Export  ·  Ctrl+E", False, "#171719")
        self.out.setObjectName("cta")
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setMaximumWidth(95)
        self.bar.hide()
        self.undo_btn = tool("undo", "Undo  ·  Ctrl+Z", lambda: self.history(False))
        self.redo_btn = tool("redo", "Redo  ·  Ctrl+Y", lambda: self.history(True))
        head = row(
            mark,
            brand,
            tool("info", "About Loopnib  ·  F1", self.about),
            button("Guide", lambda: show_guide(self), "User guide · Shift+F1"),
            sep(),
            tool("new", "New project  ·  Ctrl+N", lambda: self.settings(True)),
            button(
                "Projects", lambda: projects(self), "Recent projects · Ctrl+Shift+O"
            ),
            tool("open", "Open · Ctrl+O", self.open_file),
            tool("save", "Save", self.write, False),
            button("Save as", lambda: self.write(True)),
            tool("collect", "Collect project and media", self.collect),
            sep(),
            self.undo_btn,
            self.redo_btn,
            spacer(),
            tool("settings", "Settings", lambda: self.settings(False), False),
            tool("import", "Import", self.add_media, False),
            self.bar,
            self.out,
        )
        head.setContentsMargins(8, 5, 8, 5)
        self.kind = combo(
            [
                "Rectangle",
                "Ellipse",
                "Text",
                "Star",
                "Triangle",
                "Hexagon",
                "Drawing",
                "Vector",
            ]
        )
        self.kind.setToolTip(
            "Drawing = freehand (Ctrl+Shift+D)   •   Vector (Ctrl+Shift+V)   •   Text (Ctrl+T)"
        )
        for i in range(self.kind.count()):
            self.kind.setItemIcon(i, icon(self.kind.itemText(i)))
        self.curve = combo(CURVES)
        self.quality = combo(
            ["Adaptive", "Eco", "12%", "25%", "50%", "75%", "100%"],
            "Adaptive",
            lambda _: self.request(),
        )
        self.quality.setToolTip(
            "Eco • smaller previews and cache for low-end devices\nAdaptive • scales with playback speed\n100% • full resolution preview\nPaused frames sharpen automatically\nExport uses original media and project resolution"
        )
        self.device = combo(["CPU", "OpenGL"], "CPU", lambda _: self.request())
        self.stage = Stage(self)
        self.time = QLabel()
        self.time.setMinimumWidth(117)
        self.play_btn = tool("play", "Play  ·  Space", self.play)
        self.timeline = Timeline(self)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumWidth(318)
        self.scroll.setMaximumWidth(430)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.stats = QLabel()
        self.stats.setMaximumWidth(108)
        self.stats.setObjectName("muted")
        controls = row(
            tool("start", "First frame", lambda: self.step_to(0)),
            tool("previous", "Previous frame", lambda: self.step_to(self.f - 1)),
            self.play_btn,
            tool("next", "Next frame", lambda: self.step_to(self.f + 1)),
            tool("marker", "Toggle beat marker  ·  M", self.toggle_marker),
            self.time,
            spacer(),
            self.stats,
            self.quality,
            self.device,
        )
        tracks = row(
            self.kind,
            tool("add", "Layer", self.add, False),
            sep(),
            tool(
                "trimLeft",
                "Trim left to playhead · Alt+[",
                lambda: self.clip_command("trimLeft"),
            ),
            tool("cut", "Split · Ctrl+K", self.cut),
            tool(
                "trimRight",
                "Trim right to playhead · Alt+]",
                lambda: self.clip_command("trimRight"),
            ),
            tool(
                "place",
                "Move start to playhead · Alt+M",
                lambda: self.clip_command("place"),
            ),
            tool("copy", "Duplicate  ·  Ctrl+D", self.duplicate),
            tool("up", "Move layer up", lambda: self.reorder(1)),
            tool("down", "Move layer down", lambda: self.reorder(-1)),
            tool("delete", "Delete layer", self.delete),
            spacer(),
            self.curve,
            tool("curve", "Edit motion curve", self.control_points),
            sep(),
            tool("remove", "Zoom timeline out", lambda: self.timeline.zoom_by(0.8)),
            tool("fit", "Fit entire timeline", lambda: self.timeline.zoom_by(None)),
            tool("add", "Zoom timeline in", lambda: self.timeline.zoom_by(1.25)),
        )
        self.sections = {}
        self.jump_tools = {}
        for title, name in [
            ("Transform", "move"),
            ("Transitions", "transition"),
            ("Effects", "fx"),
        ]:
            self.jump_tools[title] = tool(
                name, "Jump to " + title, lambda k=title: self.jump_section(k)
            )
        self.properties = QLabel("  INSPECTOR")
        self.properties.setObjectName("panel")
        self.properties.setFixedHeight(34)

        def column(*widgets):
            w = QWidget()
            layout = QVBoxLayout(w)
            layout.setContentsMargins(3, 3, 3, 3)
            for widget in widgets:
                layout.addWidget(widget)
            return w

        vertical = QSplitter(Qt.Vertical)
        vertical.addWidget(column(self.stage, controls))
        vertical.addWidget(column(tracks, self.timeline))
        vertical.setSizes([470, 220])
        split = QSplitter()
        split.addWidget(vertical)
        split.addWidget(
            column(
                row(self.properties, spacer(), *self.jump_tools.values()), self.scroll
            )
        )
        split.setSizes([905, 325])
        self.setCentralWidget(column(head, split))
        self.statusBar().showMessage(
            "Drag to move   /   Corners resize   /   Round handle rotates   /   Alt + click cycles layers"
        )

    def jump_section(self, k):
        if k in self.sections:
            self.scroll.verticalScrollBar().setValue(self.sections[k].y() - 5)

    def step_to(self, f):
        self.stop()
        self.seek(f)

    def selected(self):
        return (
            self.p["layers"][self.idx]
            if 0 <= self.idx < len(self.p["layers"])
            else None
        )

    def local(self):
        d = self.selected()
        return self.f - d["start"] + d["offset"] if d else 0

    def title(self):
        self.undo_btn.setEnabled(bool(self.past))
        self.redo_btn.setEnabled(bool(self.future))
        self.setWindowTitle(
            ("* " if self.dirty else "")
            + (Path(self.path).name if self.path else "Untitled")
            + " — Loopnib"
        )

    def record(self):
        self.stop()
        self.past.append((copy.deepcopy(self.p), self.idx))
        del self.past[: -max(1, min(40, 25000 // max(1, len(self.p["layers"]))))]
        self.future.clear()
        self.mark()

    def mark(self):
        self.dirty = True
        self.autosave.start(1500)
        self.title()

    def history(self, redo):
        self.stop()
        src, dest = (self.future, self.past) if redo else (self.past, self.future)
        if src:
            if "markerHistory" in src[-1][0] and "version" not in src[-1][0]:
                dest.append(({"markerHistory": self.p.get("markers", [])}, self.idx))
                self.p["markers"] = src.pop()[0]["markerHistory"]
                self.mark()
                self.timeline.viewport().update()
                return
            dest.append((self.p, self.idx))
            self.p, self.idx = src.pop()
            self.f = min(self.f, self.p["frames"] - 1)
            self.mark()
            self.refresh()

    def refresh(self, inspect=True):
        self.title()
        self.timeline.sync()
        if inspect:
            self.inspect_layer()
        self.seek(self.f)

    def keyPressEvent(self, e):
        from PySide6.QtWidgets import QAbstractSpinBox, QLineEdit

        if (
            e.key() == Qt.Key_M
            and e.modifiers() == Qt.NoModifier
            and not isinstance(self.focusWidget(), (QLineEdit, QAbstractSpinBox))
        ):
            if not e.isAutoRepeat():
                self.toggle_marker()
            e.accept()
            return
        super().keyPressEvent(e)

    def jump(self, direction):
        self.stop()
        d = self.selected()
        if not d:
            return
        frames = [
            d["start"] + key[0] - d["offset"]
            for obj in [d, *d["fx"]]
            for keys in obj["keys"].values()
            for key in keys
        ]
        choices = [
            f
            for f in frames
            if d["start"] <= f < d["end"] and (f - self.f) * direction > 0
        ]
        if choices:
            self.seek(min(choices) if direction > 0 else max(choices))

    def seek(self, f):
        self.f = max(0, min(self.p["frames"] - 1, f))
        d = self.selected()
        for name, b in self.track_tools.items():
            enabled = d is not None
            if name in ("cut", "trimLeft", "trimRight") and d:
                enabled = d["start"] < self.f < d["end"]
            if name == "up":
                enabled = enabled and self.idx + 1 < len(self.p["layers"])
            if name == "down":
                enabled = enabled and self.idx > 0
            b.setEnabled(enabled)
        fps = self.p["fps"]
        sec = self.f // fps
        self.time.setText(
            f"{sec // 60:02}:{sec % 60:02}:{self.f % fps:02}  /  {fps} fps"
        )
        total, sub = divmod(self.p["frames"], fps)
        self.time.setToolTip(
            f"Project length {total // 60:02}:{total % 60:02}:{sub:02} • {self.p['frames']} frames"
        )
        if not self.playing:
            self.update_fields()
        self.timeline.viewport().update()
        self.request()

    def refine(self):
        if self.closing or self.playing or not self.p["layers"]:
            return
        if self.busy or self.stage.drag or self.timeline.drag:
            self.detail_timer.start(80)
            return
        self.request(detail=True)

    def request(self, detail=False):
        if self.closing:
            return
        if not detail:
            self.preview_revision += 1
            self.detail_timer.stop()
            if not self.playing and self.p["layers"]:
                self.detail_timer.start(180)
        if self.busy:
            self.pending = True
            return
        revision = self.preview_revision
        self.render_ticket = (detail, revision, self.cache)
        self.busy = True
        # Share immutable media paths. Snapshot only tracks active at this time.
        f = self.f
        tracks = self.p["layers"]
        active = []
        i = 0
        while i < len(tracks):
            d = tracks[i]
            count = 2 if d.get("matte", "None") != "None" else 1
            if Renderer.active(d, f):
                active.extend(tracks[i : i + count])
            i += count
        p = dict(self.p, layers=copy.deepcopy(active))
        p.pop("markers", None)
        gpu = self.device.currentIndex() == 1
        quality = self.quality.currentText()
        s = scale_for(quality, self.adaptive, p)
        if detail:
            display = self.stage.box()[1] * self.stage.devicePixelRatioF()
            s = paused_scale(quality, s, p, display)
        budget = (12 if quality == "Eco" else 64 if quality == "100%" else 32) << 20
        cache = self.cache
        known = set(self.thumbs)

        def work():
            start = time.monotonic()
            try:
                if self.renderer is None or self.gpu != gpu:
                    if self.renderer:
                        self.renderer.media.close()
                    self.renderer = Renderer(gpu)
                    self.gpu = gpu
                self.renderer.thumb_requests = {
                    d["path"]
                    for d in p["layers"]
                    if d["path"] and d["path"] not in known
                }
                self.renderer.thumbs = {}
                self.renderer.media.budget = budget
                self.renderer.media.trim()
                img, hit = cache.render(
                    self.renderer, p, f, s, gpu, budget, detail=detail
                )
                self.ready.emit(
                    img,
                    time.monotonic() - start,
                    f"{round(s * 100)}%  ·  "
                    + self.renderer.blend.status
                    + (" · cached" if hit else ""),
                    (dict(self.renderer.sizes), self.renderer.thumbs),
                )
            except Exception as e:
                self.ready.emit(None, 0, str(e), ({}, {}))

        self.preview.submit(work)

    def show_frame(self, img, dt, status, sizes):
        detail, revision, cache = self.render_ticket
        self.busy = False
        if self.closing:
            return
        if cache is not self.cache or (
            detail and (revision != self.preview_revision or self.playing)
        ):
            if self.pending:
                self.pending = False
                self.request()
            return
        if img is None and detail:
            self.statusBar().showMessage(
                "Could not sharpen paused preview · " + status, 5000
            )
            return
        self.detail_visible = detail
        bounds, new_thumbs = sizes
        self.media_sizes.update(bounds)
        self.thumbs.update(new_thumbs)
        while len(self.thumbs) > 128:
            self.thumbs.pop(next(iter(self.thumbs)))
        if new_thumbs:
            self.timeline.viewport().update()
        self.stage.img = img
        self.stage.update()
        self.stats.setText(
            status.split("  ·  ")[0] + "   " + str(round(dt * 1000)) + " ms"
        )
        self.stats.setToolTip(
            ("Paused detail • " if detail else "")
            + status
            + f" • {dt * 1000:.1f} ms • Choose Eco for a lower memory preview"
        )
        if img is None:
            self.statusBar().showMessage(status)
        elif (
            self.playing
            and self.quality.currentText() in ("Adaptive", "Eco")
            and not status.endswith("cached")
        ):
            # Step between stable sizes so adjacent frames share image decodes.
            ladder = (0.125, 0.1875, 0.25, 0.375, 0.5, 0.75, 1)
            load = dt * self.p["fps"]
            self.fast_frames = self.fast_frames + 1 if load < 0.55 else 0
            if load > 1:
                self.adaptive = max(
                    0.125, max((v for v in ladder if v < self.adaptive), default=0.125)
                )
            elif self.fast_frames >= 8:
                self.adaptive = min((v for v in ladder if v > self.adaptive), default=1)
                self.fast_frames = 0
        if self.pending:
            self.pending = False
            self.request()

    def stop(self):
        self.stop_audio.set()
        self.timer.stop()
        if self.playing:
            self.playing = False
            self.detail_timer.start(90)
            symbol(self.play_btn, "play", "Play  ·  Space")
            self.update_fields()

    def play(self):
        if self.playing:
            self.stop()
            return
        self.playing = True
        self.stage.setFocus()
        self.detail_timer.stop()
        self.preview_revision += 1
        if self.f == self.p["frames"] - 1:
            self.seek(0)
        else:
            self.request()
        symbol(self.play_btn, "pause", "Pause  ·  Space")
        self.start_time = time.monotonic() - self.f / self.p["fps"]
        self.stop_audio = event = threading.Event()

        def audio(p, f):
            try:
                play_audio(p, f, event)
            except Exception as e:
                self.notice.emit("Audio unavailable • " + str(e))

        audible = [
            d
            for d in self.p["layers"]
            if d["audio"]
            and not d.get("muted")
            and d["visible"]
            and (d["volume"] or d["keys"].get("volume"))
            and d["end"] > self.f
        ]
        if audible:
            self.audio.submit(
                audio, dict(self.p, layers=[copy.deepcopy(d) for d in audible]), self.f
            )
        self.timer.start(max(5, 500 // self.p["fps"]))

    def tick(self):
        f = int((time.monotonic() - self.start_time) * self.p["fps"])
        if f >= self.p["frames"]:
            self.stop()
        if f != self.f:
            self.seek(f)
            if (
                self.timeline.ox() + self.f * self.timeline.zoom
                >= self.timeline.viewport().width()
            ):
                self.timeline.horizontalScrollBar().setValue(
                    int(self.f * self.timeline.zoom)
                )

    def append(self, d):
        self.stage.pinned = None
        self.p["layers"].append(d)
        self.p["frames"] = max(self.p["frames"], d["end"])
        self.idx = len(self.p["layers"]) - 1
        self.timeline.verticalScrollBar().setValue(0)
        self.refresh()

    def add(self):
        self.record()
        d = layer(self.kind.currentText(), self.p, self.f)
        if d["kind"] in ("Drawing", "Vector"):
            d["stroke"] = 8
            self.stage.pen_layer = d
            self.stage.node_index = None
            if d["kind"] == "Vector":
                d.update(nodes=[], closed=False, filled=False)
        self.append(d)

    def duplicate(self):
        if self.selected():
            self.record()
            d = copy.deepcopy(self.selected())
            d["name"] += " copy"
            self.append(d)

    def delete(self):
        if self.selected():
            self.record()
            old = self.p["layers"].pop(self.idx)
            self.fit_end(old["end"])
            self.idx = min(self.idx, len(self.p["layers"]) - 1)
            self.refresh()

    def reorder(self, delta):
        i = self.idx
        layers = self.p["layers"]
        if self.selected() and 0 <= i + delta < len(layers):
            self.record()
            layers.insert(i + delta, layers.pop(i))
            self.idx += delta
            self.refresh()

    def cut(self):
        d = self.selected()
        if d and (
            d.get("matte", "None") != "None"
            or (
                self.idx > 0
                and self.p["layers"][self.idx - 1].get("matte", "None") != "None"
            )
        ):
            self.statusBar().showMessage(
                "Detach the matte before splitting paired layers.", 5000
            )
            return
        if d and d["start"] < self.f < d["end"]:
            self.record()
            self.p["layers"].insert(self.idx + 1, split(d, self.f))
            self.idx += 1
            self.refresh()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls()]
        if len(paths) == 1 and paths[0].lower().endswith(".xml"):
            self.xml_file(paths[0])
        elif len(paths) == 1 and paths[0].lower().endswith(".mforge"):
            self.open_file(paths[0])
        else:
            self.add_media(paths)
        e.acceptProposedAction()

    def add_media(self, paths=None):
        self.stop()
        if paths is None:
            paths = QFileDialog.getOpenFileNames(self, "Import local media")[0]
        for path in paths:
            try:
                d = inspect(path, self.p, self.f)
                self.record()
                self.append(d)
            except Exception as e:
                QMessageBox.warning(self, "Import failed", str(e))

    def relink(self):
        path = QFileDialog.getOpenFileName(self, "Replace source")[0]
        if path:
            try:
                d = inspect(path, self.p, self.f)
                if (
                    not self.selected().get("missingSource")
                    and d["kind"] != self.selected()["kind"]
                ):
                    raise ValueError("Choose the same media type")
                self.record()
                self.timeline.waves.reset()
                self.selected().update(path=d["path"], audio=d["audio"])
                if self.selected().pop("missingSource", None):
                    self.selected().update(kind=d["kind"], visible=True)
                self.refresh()
            except Exception as e:
                QMessageBox.warning(self, "Relink failed", str(e))

    def recover_save(self):
        if self.dirty:
            try:
                save(self.p, RECOVERY)
            except Exception as e:
                self.notice.emit(str(e))

    def clean(self):
        self.autosave.stop()
        self.dirty = False
        RECOVERY.unlink(missing_ok=True)
        self.title()

    def write(self, choose=False):
        path = self.path
        if choose or not path:
            path = QFileDialog.getSaveFileName(
                self, "Save project", "Edit.mforge", "Loopnib (*.mforge)"
            )[0]
        if not path:
            return False
        try:
            save(self.p, path)
            self.path = path
            remember(path)
            self.clean()
            return True
        except Exception as e:
            QMessageBox.warning(self, "Save failed", str(e))
        return False

    def confirm(self):
        self.stop()
        if not self.dirty:
            return True
        a = QMessageBox.question(
            self,
            "Unsaved changes",
            "Save this project?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        )
        return a == QMessageBox.Discard or (a == QMessageBox.Save and self.write())

    def reset(self, p, path=None):
        self.stage.pinned = None
        self.timeline.horizontalScrollBar().setValue(0)
        self.timeline.verticalScrollBar().setValue(0)
        self.cache = FrameCache()
        self.fast_frames = 0
        self.adaptive = 0.5
        self.timeline.waves.reset()
        self.stage.pen_layer = None
        self.thumbs.clear()
        self.media_sizes.clear()
        self.p = p
        self.path = path
        remember(path)
        self.idx = len(p["layers"]) - 1
        self.f = 0
        self.past.clear()
        self.future.clear()
        self.clean()
        self.refresh()

    def open_file(self, path=None):
        path = (
            path
            or QFileDialog.getOpenFileName(
                self, "Open project", "", "Loopnib (*.mforge)"
            )[0]
        )
        if not path:
            return
        try:
            if self.path and Path(self.path).resolve() == Path(path).resolve():
                self.statusBar().showMessage("This project is already open", 3000)
                return
            p = load(path)
            if self.confirm():
                self.reset(
                    p,
                    None
                    if Path(path).resolve() == ROOT / "examples/Orbit.mforge"
                    else path,
                )
        except Exception as e:
            QMessageBox.warning(self, "Open failed", str(e))

    def settings(self, new):
        self.stop()
        base = project() if new else self.p
        dlg = QDialog(self)
        dlg.setWindowTitle("New project" if new else "Canvas settings")
        form = QFormLayout(dlg)
        fields = {}
        for label, k, limit in [
            ("Width", "w", 8192),
            ("Height", "h", 8192),
            ("Frames per second", "fps", 240),
            ("Duration in frames", "frames", 10000000),
        ]:
            b = QSpinBox()
            b.setRange(1, limit)
            b.setValue(base[k])
            fields[k] = b
            form.addRow(label, b)
        from canvas import picker

        form.insertRow(0, picker(fields))

        def pick():
            c = QColorDialog.getColor(QColor(bg.text()), self)
            if c.isValid():
                bg.setText(c.name())

        if not new:

            def xml():
                dlg.reject()
                self.xml_file()

            form.addRow(button("Import XML project or preset…", xml))
        bg = button(base["bg"], pick)
        form.addRow("Background", bg)
        ok = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok.accepted.connect(dlg.accept)
        ok.rejected.connect(dlg.reject)
        form.addRow(ok)
        if not dlg.exec():
            return
        values = {k: b.value() for k, b in fields.items()}
        values["bg"] = bg.text()
        if new:
            if self.confirm():
                base.update(values)
                self.reset(base)
        else:
            if any(m[0] >= values["frames"] for m in self.p.get("markers", [])):
                QMessageBox.warning(
                    self,
                    "Duration",
                    "Remove later markers before shortening the composition.",
                )
                return
            if any(d["end"] > values["frames"] for d in self.p["layers"]):
                QMessageBox.warning(
                    self, "Duration", "Trim layers before shortening the composition."
                )
                return
            self.record()
            self.p.update(values)
            self.refresh()

    def set_progress(self, n):
        self.bar.setValue(n)

    def task(self, fn):
        if self.working:
            return
        self.working = True
        self.out.setText("Cancel")
        self.cancel.clear()
        self.bar.show()
        self.bar.setValue(0)

        def work():
            try:
                fn()
                self.finished.emit("Finished")
            except Exception as e:
                self.finished.emit(str(e))

        self.jobs.submit(work)

    def done(self, result):
        self.out.setEnabled(True)
        self.bar.setRange(0, 100)
        self.working = False
        self.bar.hide()
        self.out.setText("Export")
        self.statusBar().showMessage(result, 15000)
        if result != "Finished" and result != "Export cancelled":
            QMessageBox.warning(self, "Processing", result)
        self.request()

    def collect(self):
        from media import collect

        if self.working:
            return
        path = QFileDialog.getSaveFileName(
            self, "New collection folder", "Collected project"
        )[0]
        if not path:
            return
        p = copy.deepcopy(self.p)
        self.task(lambda: collect(p, path))
        self.out.setText("Copying…")
        self.out.setEnabled(False)
        self.bar.setRange(0, 0)

    def proxy(self):
        if not self.working:
            path = self.selected()["path"]
            self.task(lambda: generate_proxy(path))
            self.out.setText("Proxy…")
            self.out.setEnabled(False)
            self.bar.setRange(0, 0)

    def render_file(self):
        if self.working:
            self.cancel.set()
            return
        self.stop()
        path = QFileDialog.getSaveFileName(
            self,
            "Render",
            "Motion.mp4",
            "H.264 (*.mp4);;ProRes (*.mov);;Animation (*.gif);;Audio (*.wav);;Current frame (*.png)",
        )[0]
        if not path:
            return
        p, f = copy.deepcopy(self.p), self.f
        if Path(path).suffix.lower() == ".png":

            def png():
                if any(
                    d["path"] and Path(d["path"]).resolve() == Path(path).resolve()
                    for d in p["layers"]
                ):
                    raise ValueError("Choose a different file")
                a = Renderer().frame(p, f)
                if not image(a).save(path):
                    raise ValueError("PNG write failed")

            self.task(png)
            return
        crf = 18
        if path.lower().endswith(".mp4"):
            crf, ok = QInputDialog.getInt(
                self, "H.264", "CRF • lower is higher quality", 18, 0, 51
            )
            if not ok:
                return
        self.task(lambda: export(p, path, crf, self.progress.emit, self.cancel.is_set))

    def closeEvent(self, e):
        if self.working:
            self.statusBar().showMessage(
                "Wait for the current job or cancel video export."
            )
            e.ignore()
            return
        if not self.confirm():
            e.ignore()
            return
        self.closing = True
        self.detail_timer.stop()
        self.timeline.waves.close()
        self.pending = False
        self.clean()

        def release():
            if self.renderer:
                self.renderer.media.close()
                if self.renderer.blend.ctx:
                    self.renderer.blend.ctx.release()
                self.renderer = None

        self.preview.submit(release).result()
        for pool in (self.preview, self.jobs, self.audio):
            pool.shutdown(wait=True)
        e.accept()


def main():
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Loopnib.Desktop")
    app = QApplication(sys.argv)
    app.setApplicationName("Loopnib")
    app.setWindowIcon(icon("mark"))
    app.setStyle("Fusion")
    CACHE.mkdir(exist_ok=True)
    from art import restore_fonts

    restore_fonts()
    from desktop import instance, receive

    project_path = str(Path(sys.argv[1]).resolve()) if len(sys.argv) > 1 else ""
    try:
        server = instance(project_path)
    except RuntimeError as e:
        QMessageBox.warning(None, "Loopnib", str(e))
        return
    if server is None:
        return
    w = Editor()
    receive(server, w)
    if (
        RECOVERY.exists()
        and QMessageBox.question(w, "Recovery", "Restore the last unsaved session?")
        == QMessageBox.Yes
    ):
        try:
            w.p = load(RECOVERY)
            w.idx = len(w.p["layers"]) - 1
            w.mark()
            w.refresh()
        except Exception as e:
            QMessageBox.warning(w, "Recovery", str(e))
    elif len(sys.argv) > 1:
        try:
            w.reset(
                load(project_path),
                None
                if Path(project_path) == ROOT / "examples/Orbit.mforge"
                else project_path,
            )
        except Exception as e:
            QMessageBox.warning(w, "Open failed", str(e))
    w.show()
    if app.primaryScreen().availableGeometry().height() < 825:
        w.showMaximized()
    code = app.exec()
    server.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
