import json
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from blend import MODES
from desktop import setup
from effects import FX
from icons import icon, symbol
from model import PROPS, put, save, value


class CostBadge(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.flag.move(obj.width() - 15, 3)
        return False


def row(*items):
    widget = QWidget()
    from PySide6.QtWidgets import QSizePolicy

    widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    box = QHBoxLayout(widget)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(4)
    for item in items:
        box.addWidget(item)
    return widget


def button(text, fn, tip=""):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tip)
    symbols = {
        "↑": ("up", "Move effect or layer up"),
        "↓": ("down", "Move effect or layer down"),
        "×": ("close", "Remove effect"),
        "+": ("add", "Add effect"),
    }
    if text in symbols:
        symbol(b, *symbols[text])
    b.clicked.connect(lambda checked=False: fn())
    return b


def combo(items, current=None, fn=None):
    c = QComboBox()
    c.addItems(items)
    if current is not None:
        c.setCurrentText(current)
    if fn:
        c.textActivated.connect(fn)
    return c


class Inspector:
    def inspect_layer(self):
        old = (
            self.scroll.verticalScrollBar().value()
            if getattr(self, "inspected", None) is self.selected()
            else 0
        )
        self.inspected = self.selected()
        self.effect_headers = []
        body = QWidget()
        form = QFormLayout(body)
        form.setContentsMargins(8, 8, 8, 8)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setSpacing(6)
        self.fields = []
        self.sections.clear()
        d = self.selected()
        for b in self.jump_tools.values():
            b.setEnabled(bool(d and d["kind"] != "Audio"))
        form.setFormAlignment(Qt.AlignTop)
        if d is None:
            form.addRow(
                QLabel(
                    "Start with media or an example."
                    if not self.p["layers"]
                    else "Select a layer to edit its properties."
                )
            )
            from workspace import projects

            form.addRow(button("New project  ·  Ctrl+N", lambda: self.settings(True)))
            form.addRow(
                button("Recent projects  ·  Ctrl+Shift+O", lambda: projects(self))
            )
            form.addRow(button("Import media", self.add_media))
            form.addRow(button("Import XML project or preset…", self.xml_file))
            form.addRow(
                button(
                    "Open Orbit example",
                    lambda: self.open_file(
                        str(
                            Path(__file__).resolve().parents[1]
                            / "examples"
                            / "Orbit.mforge"
                        )
                    ),
                )
            )
            if sys.platform == "win32":
                form.addRow(
                    button(
                        "Set up desktop and project files",
                        lambda: setup(self),
                        "Create a desktop shortcut and register .mforge for your account",
                    )
                )
            helptext = QLabel(
                "Move a layer by dragging it in the preview. Drag its corners to resize it.\n\nUse Alt + click for overlapping layers. Drag a clip along its track to change when it starts."
            )
            helptext.setWordWrap(True)
            helptext.setObjectName("muted")
            form.addRow(helptext)
            self.scroll.setWidget(body)
            return

        def change(obj, k, v):
            if obj[k] != v:
                self.record()
                obj[k] = v
                self.refresh()

        def line(k):
            field = QLineEdit(d[k])
            field.editingFinished.connect(lambda: change(d, k, field.text()))
            form.addRow(k.title(), field)

        def options(k, items):
            form.addRow(k.title(), combo(items, d[k], lambda v: change(d, k, v)))

        def color(k):
            def pick():
                c = QColorDialog.getColor(QColor(d[k]), self)
                if c.isValid():
                    change(d, k, c.name())

            b = button(d[k], pick)
            b.setStyleSheet("border-left: 16px solid " + d[k])
            return b

        def numeric(obj, k, spec):
            field = QDoubleSpinBox()
            field.setMinimumWidth(96)
            field.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            field.setDecimals(3)
            field.setRange(spec[1], spec[2])
            field.setSingleStep(0.05 if spec[2] <= 10 else 1)
            field.setKeyboardTracking(False)

            def edit(v):
                self.record()
                self.assign(obj, k, v)
                self.refresh(False)
                self.update_fields()

            field.valueChanged.connect(edit)

            def key():
                t = self.local()
                existing = any(a[0] == t for a in obj["keys"].get(k, []))
                self.record()
                put(
                    obj,
                    k,
                    t,
                    field.value(),
                    self.curve.currentText(),
                    self.handles,
                    existing,
                )
                self.refresh(False)
                self.update_fields()

            b = button(
                "◇", key, "Toggle key at cursor. Right click to set outgoing easing."
            )
            symbol(b, "key", "Toggle key")
            b.setContextMenuPolicy(Qt.CustomContextMenu)

            def curve():
                self.control_points((obj, k))

            b.customContextMenuRequested.connect(lambda pt: curve())
            self.fields.append((obj, k, field, b))
            if k in ("fadeIn", "fadeOut"):
                b.hide()
            labels = {
                "x": "Position X",
                "y": "Position Y",
                "scale": "Scale %",
                "opacity": "Opacity %",
                "rotation": "Rotation °",
                "fadeIn": "Fade in",
                "fadeOut": "Fade out",
                "size": "Font size",
                "volume": "Volume %",
            }
            form.addRow(labels.get(k, k.capitalize()), row(field, b))

        def title(text, cost=False):
            label = QLabel(text.upper())
            if text in self.jump_tools:
                self.sections[text] = label
            if cost:
                from html import escape

                label.setText(
                    escape(text.upper()) + " <sup style='color:#ff686d'>!</sup>"
                )
                label.setToolTip("Resource heavy · preview may slow down")
            label.setObjectName("section")
            form.addRow(label)
            return label

        title(d["kind"] + "   /   " + str(d["end"] - d["start"]) + " frames")
        line("name")
        if d["path"] or d.get("missingSource"):
            form.addRow(
                button(
                    "Relink source", self.relink, d["path"] or d.get("missingSource")
                )
            )
            if d["kind"] == "Video":
                form.addRow(button("Build 360p proxy", self.proxy))
        if d["audio"]:
            title("Audio")
            if d["kind"] == "Video":
                form.addRow(button("Extract audio to layer", self.detach_audio))
            form.addRow(
                button("Unmute" if d.get("muted") else "Mute", self.toggle_mute)
            )
            numeric(d, "volume", PROPS["volume"])
            form.addRow(
                button(
                    "Volume curve…",
                    lambda: self.control_points((d, "volume")),
                    "Add two volume keys, then adjust their easing",
                )
            )
        if d["kind"] != "Audio":
            options("blend", MODES)
            d.setdefault("matte", "None")
            d.setdefault("samples", 1)
            options(
                "matte",
                [
                    "None",
                    "Alpha above",
                    "Inverse Alpha above",
                    "Luma above",
                    "Inverse Luma above",
                ],
            )
            form.addRow(
                "Motion samples",
                combo(
                    ["1", "2", "4", "8", "16", "32"],
                    str(d["samples"]),
                    lambda v: change(d, "samples", int(v)),
                ),
            )
            form.addRow(
                "Clip shape",
                combo(
                    ["None", "Ellipse", "Diamond", "Rounded"],
                    d["mask"],
                    lambda name: change(d, "mask", name),
                ),
            )
            if not d["path"]:
                if d["kind"] == "Text":
                    form.addRow(button("Edit text…", self.edit_text))
                    from workspace import fonts_panel

                    fonts_panel(form, d, change)
                    form.addRow(button("Import font…", self.font_file))
                if d["kind"] in ("Vector", "Drawing"):
                    active = self.stage.pen_layer is d
                    form.addRow(
                        button(
                            "Finish drawing  ·  Esc" if active else "Edit drawing",
                            self.toggle_pen,
                        )
                    )
                    if active:
                        hint = QLabel(
                            "Click for corners. Drag new points for curves. Move nodes or handles. Ctrl + click removes a point."
                            if d["kind"] == "Vector"
                            else "Drag on the canvas to draw. Stroke adjusts pen width."
                        )
                        hint.setWordWrap(True)
                        form.addRow(hint)
                    if d["kind"] == "Vector":
                        form.addRow(
                            row(
                                button(
                                    "Open path" if d["closed"] else "Close path",
                                    lambda: self.path_action("closed"),
                                ),
                                button(
                                    "Unfill" if d["filled"] else "Fill",
                                    lambda: self.path_action("filled"),
                                ),
                            )
                        )
                    form.addRow(
                        row(
                            button("Remove last", lambda: self.path_action("undo")),
                            button("Clear", lambda: self.path_action("clear")),
                        )
                    )
                options("gradient", ["Solid", "Linear", "Radial"])
                form.addRow(row(color("color"), color("color2")))
            title("Transform")

            def center():
                self.record()
                for k, v in (("x", 0), ("y", 0), ("scale", 100), ("rotation", 0)):
                    self.assign(d, k, v)
                self.refresh(False)

            form.addRow(button("Reset placement", center))
            keys = ["x", "y", "scale", "rotation", "opacity"]
            if not d["path"]:
                keys += ["width", "height", "stroke"]
            if d["kind"] == "Text":
                keys += ["size"]
            keys += ["fadeIn", "fadeOut"]
            for k in keys:
                numeric(d, k, PROPS[k])
            title("Transitions")
            transitions = combo(
                [
                    kind + " " + end
                    for kind in ["Fade", "Wipe", "Iris", "Defocus", "Zoom"]
                    for end in ["in", "out"]
                ]
            )

            def apply_transition():
                from model import transition

                n, ok = QInputDialog.getInt(
                    self,
                    "Transition",
                    "Duration in frames",
                    max(1, self.p["fps"] // 2),
                    1,
                    100000,
                )
                if ok:
                    try:
                        self.record()
                        transition(d, transitions.currentText(), n)
                        self.refresh()
                    except ValueError as e:
                        QMessageBox.warning(self, "Transition", str(e))

            form.addRow(row(transitions, button("Apply", apply_transition)))
            title("Effects")
            if getattr(self, "show_new_fx", False) or not any(
                f is getattr(self, "expanded_fx", None) for f in d["fx"]
            ):
                self.expanded_fx = None

            def fold(item):
                self.expanded_fx = None if self.expanded_fx is item else item
                self.fx_target = item
                self.inspect_layer()

            from filters import heavy

            form.addRow(button("Add effect…    Ctrl+F", self.add_effect))
            form.addRow(
                row(
                    button("Save stack", lambda: self.stack_file(True)),
                    button("Load stack", lambda: self.stack_file(False)),
                )
            )

            def move(i, step):
                self.record()
                item = d["fx"].pop(i)
                if step:
                    d["fx"].insert(max(0, i + step), item)
                self.refresh()

            for i, fx in enumerate(d["fx"]):
                opened = self.expanded_fx is fx
                head = button(
                    f"{i + 1:02d}    {fx['type']}"
                    + ("    ·    Off" if not fx["enabled"] else ""),
                    lambda item=fx: fold(item),
                )
                head.setIcon(icon("down" if opened else "next"))
                head.setObjectName("effectRow")
                head.setStyleSheet(
                    "text-align:left;padding:6px 8px;background:"
                    + ("#414146" if opened else "#2c2c30")
                )
                self.effect_headers.append(head)
                if fx["type"] in heavy:
                    badge = CostBadge(head)
                    badge.flag = QLabel("!", head)
                    badge.flag.setStyleSheet(
                        "color:#ff686d;background:transparent;font-weight:bold"
                    )
                    badge.flag.setAttribute(Qt.WA_TransparentForMouseEvents)
                    head.installEventFilter(badge)
                    head.setToolTip("Resource heavy · preview may slow down")
                form.addRow(head)
                if not opened:
                    continue
                form.addRow(
                    row(
                        button(
                            "On" if fx["enabled"] else "Off",
                            lambda a=fx: change(a, "enabled", not a["enabled"]),
                        ),
                        button("↑", lambda j=i: move(j, -1)),
                        button("↓", lambda j=i: move(j, 1)),
                        button("×", lambda j=i: move(j, 0)),
                    )
                )
                if fx["type"] == "Shape Mask":
                    modes = ["Include", "Exclude"]
                    form.addRow(
                        "Mask",
                        combo(
                            modes,
                            modes[int(fx["exclude"] >= 0.5)],
                            lambda mode, item=fx: change(
                                item, "exclude", modes.index(mode)
                            ),
                        ),
                    )
                    channels = ("red", "green", "blue")
                    rgb = QColor(*(round(fx[channel]) for channel in channels))

                    def pick_mask(item=fx, current=rgb):
                        chosen = QColorDialog.getColor(current, self, "Mask color")
                        if chosen.isValid():
                            self.record()
                            item.update(zip(channels, chosen.getRgb()[:3]))
                            self.refresh()

                    swatch = button(rgb.name(), pick_mask)
                    swatch.setStyleSheet("border-left:16px solid " + rgb.name())
                    form.addRow("Color", swatch)
                for k, spec in FX[fx["type"]][1].items():
                    if fx["type"] == "Shape Mask" and k in (
                        "exclude",
                        "red",
                        "green",
                        "blue",
                    ):
                        continue
                    numeric(fx, k, spec)
        self.update_fields()
        self.guard.bind(body)
        self.scroll.setWidget(body)
        form.activate()
        from PySide6.QtCore import QTimer

        target = None

        def restore():
            if self.scroll.widget() is not body:
                return
            form.activate()
            pos = (
                target.mapTo(body, target.rect().topLeft()).y() - 4
                if target is not None
                else old
            )
            self.scroll.verticalScrollBar().setValue(pos)

        for fx, head in zip(d["fx"], self.effect_headers):
            if fx is getattr(self, "fx_target", None):
                target = head
        self.fx_target = None
        if getattr(self, "show_new_fx", False) and self.effect_headers:
            target = self.effect_headers[-1]
        self.show_new_fx = False
        restore()
        QTimer.singleShot(0, body, restore)

    def stack_file(self, writing):
        d = self.selected()
        if writing:
            path = QFileDialog.getSaveFileName(
                self, "Save stack", "Stack.mfx", "Stack (*.mfx)"
            )[0]
            if path:
                try:
                    save(d["fx"], path)
                except OSError as exc:
                    QMessageBox.warning(self, "Cannot write preset", str(exc))
        else:
            path = QFileDialog.getOpenFileName(self, "Load stack", "", "Stack (*.mfx)")[
                0
            ]
            if not path:
                return
            try:
                with open(path, encoding="utf8") as file:
                    stack = json.load(file)
                from model import check_stack

                check_stack(stack)
                self.record()
                self.show_new_fx = True
                d["fx"].extend(stack)
                self.refresh()
            except Exception as error:
                QMessageBox.warning(self, "Cannot read preset", str(error))

    def update_fields(self):
        t = self.local()
        for obj, k, field, b in self.fields:
            field.blockSignals(True)
            field.setValue(value(obj, k, t))
            field.blockSignals(False)
            keys = obj["keys"].get(k, [])
            key = next((x for x in keys if x[0] == t), None)
            b.setIcon(
                icon(
                    "active" if key else "keyed" if keys else "key",
                    "#ffffff" if keys else "#8b8b90",
                )
            )
            b.setToolTip(
                (key[2] if key else "Toggle key")
                + " • right click to apply current curve"
            )

    def assign(self, obj, k, v):
        if k in PROPS and "kind" in obj:
            v = min(PROPS[k][2], max(PROPS[k][1], v))
            if k == "fadeIn":
                obj.pop("fadeOrigin", None)
            if k == "fadeOut":
                obj.pop("fadeLimit", None)
        if obj["keys"].get(k):
            t = self.local()
            key = next((x for x in obj["keys"][k] if x[0] == t), None)
            if key:
                key[1] = v
            else:
                put(obj, k, t, v, self.curve.currentText(), self.handles)
        else:
            obj[k] = v

    def control_points(self, preferred=None):
        from curves import edit

        edit(self, preferred)
