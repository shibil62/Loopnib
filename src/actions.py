"""Menus and layer editing commands."""

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from art import import_font
from browser import choose
from context_menu import ContextMenu
from effects import effect
from icons import icon


class Actions:
    def about(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

        dlg = QDialog(self)
        dlg.setWindowTitle("About Loopnib")
        dlg.setFixedWidth(400)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 24, 24, 24)
        mark = QLabel()
        mark.setPixmap(icon("mark").pixmap(68, 68))
        layout.addWidget(mark)
        layout.addWidget(
            QLabel("<h2>loopnib</h2>Version 1.0.0 &nbsp; · &nbsp; Created by Shibil")
        )
        desc = QLabel(
            "A lightweight desktop editor for motion graphics, video and animated type."
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)
        from PySide6.QtWidgets import QCheckBox

        automatic = QCheckBox("Check GitHub daily for updates")
        automatic.setChecked(self.updates.enabled())
        automatic.toggled.connect(
            lambda enabled: self.updates.settings.setValue("enabled", enabled)
        )
        layout.addWidget(automatic)
        check = QPushButton("Check for updates")
        check.clicked.connect(lambda: self.updates.check(True))
        layout.addWidget(check)
        layout.addSpacing(12)
        layout.addWidget(QLabel("<b>Support development</b>"))
        note = QLabel(
            "Share your work, report a bug or follow Shibil on GitHub."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        for label, url in [
            ("GitHub   /   shibil62", "https://github.com/shibil62"),
            ("Instagram   /   @sshbiill", "https://www.instagram.com/sshbiill/"),
        ]:
            b = QPushButton(label)
            b.clicked.connect(
                lambda checked=False, u=url: QDesktopServices.openUrl(QUrl(u))
            )
            layout.addWidget(b)
        dlg.exec()
        dlg.deleteLater()

    def new_kind(self, kind):
        self.kind.setCurrentText(kind)
        self.add()

    def add_effect(self, name=None):
        d = self.selected()
        if not d or d["kind"] == "Audio":
            return
        self.stop()
        name = name or choose(self, d)
        if name:
            self.record()
            d["fx"].append(effect(name))
            self.show_new_fx = True
            self.refresh()

    def font_file(self):
        path = QFileDialog.getOpenFileName(
            self,
            "Import local font",
            "",
            "Fonts (*.ttf *.otf *.ttc *.otc *.woff *.woff2);;All files (*)",
        )[0]
        if not path:
            return
        try:
            names = import_font(path)
            family = names[0]
            if len(names) > 1:
                family, ok = QInputDialog.getItem(
                    self, "Font collection", "Choose family", names, 0, False
                )
                if not ok:
                    return
            self.record()
            self.selected()["font"] = family
            self.refresh()
        except Exception as e:
            QMessageBox.warning(self, "Font import", str(e))

    def edit_text(self):
        d = self.selected()
        text, ok = QInputDialog.getMultiLineText(
            self, "Text", "Layer content", d["text"]
        )
        if ok:
            self.record()
            d["text"] = text
            self.refresh()

    def toggle_pen(self):
        self.stage.pen_layer = (
            None if self.stage.pen_layer is self.selected() else self.selected()
        )
        self.stage.node_index = None
        self.refresh()

    def path_action(self, kind):
        d = self.selected()
        self.record()
        if kind == "clear":
            d["nodes" if d["kind"] == "Vector" else "points"] = []
            d["closed"] = False
        elif kind == "undo":
            arr = d["nodes" if d["kind"] == "Vector" else "points"]
            if arr:
                arr.pop()
            if len(arr) < 3:
                d["closed"] = False
        else:
            d[kind] = not d.get(kind)
        self.refresh()

    def rename_layer(self):
        d = self.selected()
        if d:
            name, ok = QInputDialog.getText(
                self, "Rename layer", "Name", text=d["name"]
            )
            if ok and name.strip():
                self.record()
                d["name"] = name.strip()
                self.refresh()

    def visibility(self):
        d = self.selected()
        if d:
            self.record()
            d["visible"] = not d["visible"]
            self.refresh()

    def copy_fx(self):
        if self.selected():
            self.fx_clipboard = copy.deepcopy(self.selected()["fx"])

    def paste_fx(self):
        d = self.selected()
        if not d or d["kind"] == "Audio":
            return
        from browser import names_for

        allowed = {name for _, name in names_for(d)}
        new = [e for e in getattr(self, "fx_clipboard", []) if e["type"] in allowed]
        if new:
            self.record()
            self.show_new_fx = True
            d["fx"].extend(copy.deepcopy(new))
            self.refresh()

    def save_audio(self):
        from pathlib import Path

        from output import extract_file

        if self.working:
            return
        d = self.selected()
        path, fmt = QFileDialog.getSaveFileName(
            self,
            "Save clip audio",
            Path(d["path"]).stem + " audio",
            "WAV (*.wav);;MP3 (*.mp3)",
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".mp3" if fmt.startswith("MP3") else ".wav"
        p = dict(
            fps=self.p["fps"], layers=[{"path": a["path"]} for a in self.p["layers"]]
        )
        clip = copy.deepcopy(d)
        self.task(lambda: extract_file(p, clip, path))
        self.out.setText("Audio…")
        self.out.setEnabled(False)
        self.bar.setRange(0, 0)

    def toggle_mute(self):
        d = self.selected()
        if d and d["audio"]:
            self.record()
            d["muted"] = not d.get("muted", False)
            self.refresh()

    def detach_audio(self):
        d = self.selected()
        if not d or d["kind"] != "Video" or not d["audio"]:
            return
        from model import layer

        self.record()
        track = layer("Audio", self.p, d["start"])
        track.update(
            audio=True,
            path=d["path"],
            offset=d["offset"],
            end=d["end"],
            volume=d["volume"],
            name="Audio · " + d["name"],
            visible=d["visible"],
        )
        if d["keys"].get("volume"):
            track["keys"]["volume"] = copy.deepcopy(d["keys"]["volume"])
        d["muted"] = True
        self.append(track)
        self.timeline.reveal(self.idx)
        self.statusBar().showMessage(
            "Audio extracted to a separate layer. Original sound muted.", 5000
        )

    def shorten(self, end):
        # The end is exclusive, just like the renderer's frame range.
        if not 0 < end < self.p["frames"]:
            return
        self.p["frames"] = end
        if "markers" in self.p:
            self.p["markers"] = [m for m in self.p["markers"] if m[0] < end]
        self.f = min(self.f, end - 1)
        self.statusBar().showMessage(
            f"Project shortened to {end} frames. Ctrl+Z to undo.", 5000
        )

    def fit_end(self, previous=None):
        end = max((d["end"] for d in self.p["layers"]), default=0)
        if not end or end >= self.p["frames"]:
            return
        if previous is None:
            self.record()
        elif end >= previous:
            return
        self.shorten(end)
        if previous is None:
            self.refresh()

    def end_here(self):
        end = self.f
        if not end:
            return
        self.stop()
        if (
            QMessageBox.question(
                self,
                "End project at playhead",
                f"Keep the first {end} frames? This trims all layers, including audio "
                "and backgrounds, and removes later clips and markers. Ctrl+Z restores them.",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            != QMessageBox.Yes
        ):
            return
        self.record()
        selected = self.selected()
        layers = [d for d in self.p["layers"] if d["start"] < end]
        self.p["layers"] = layers
        self.idx = next(
            (i for i, d in enumerate(layers) if d is selected), len(layers) - 1
        )
        for d in layers:
            d["end"] = min(d["end"], end)
        self.shorten(end)
        self.refresh()

    def clip_command(self, command):
        d = self.selected()
        if not d:
            return
        f = self.f
        previous = d["end"]
        length = previous - d["start"]
        if command == "place":
            if f == d["start"]:
                return
            if f + length > 10000000:
                self.statusBar().showMessage("Move exceeds project length limit", 4000)
                return
            self.record()
            d.update(start=f, end=f + length)
            self.p["frames"] = max(self.p["frames"], f + length)
        else:
            if not d["start"] < f < d["end"]:
                return
            from model import split

            self.record()
            after = split(d, f)
            if command == "trimLeft":
                d.update(after)
        self.fit_end(previous)
        self.refresh()
        self.timeline.reveal(self.idx)

    def make_menu(self):
        d = self.selected()
        menu = ContextMenu(self)

        def add(label, func, ico=None, enabled=True):
            a = menu.addAction(label)
            if ico:
                a.setIcon(icon(ico))
            a.setEnabled(enabled)
            a.triggered.connect(lambda checked=False: func())

        add("Rename\tF2", self.rename_layer)
        if d["kind"] == "Text":
            add("Edit text", self.edit_text, "Text")
        if d["kind"] in ("Drawing", "Vector"):
            add("Toggle drawing mode", self.toggle_pen, "Drawing")
        if d["path"] or d.get("missingSource"):
            add("Replace media…", self.relink, "open")
        if d["kind"] == "Video":
            if d["audio"]:
                add("Extract audio to layer", self.detach_audio, "Audio")
            add("Build preview proxy", self.proxy, enabled=not self.working)
        if d["audio"]:
            add(
                "Save clip audio as WAV or MP3…",
                self.save_audio,
                enabled=not self.working,
            )
        if d["audio"]:
            add("Unmute audio" if d.get("muted") else "Mute audio", self.toggle_mute)
        add("Hide" if d["visible"] else "Show", self.visibility, "eye")
        menu.addSeparator()
        add("Duplicate\tCtrl+D", self.duplicate, "copy")
        add(
            "Split at playhead\tCtrl+K", self.cut, "cut", d["start"] < self.f < d["end"]
        )
        for key, text in [
            ("trimLeft", "Trim left to playhead"),
            ("trimRight", "Trim right to playhead"),
            ("place", "Move start to playhead"),
        ]:
            add(
                text,
                lambda k=key: self.clip_command(k),
                key,
                key == "place" or d["start"] < self.f < d["end"],
            )
        add(
            "Move up",
            lambda: self.reorder(1),
            "up",
            self.idx + 1 < len(self.p["layers"]),
        )
        add("Move down", lambda: self.reorder(-1), "down", self.idx > 0)
        if d["kind"] != "Audio":
            menu.addSeparator()
            add("Reset placement", self.center_layer, "fit")
            add("Add effect…\tCtrl+F", self.add_effect, "fx")
            add("Copy effects\tCtrl+Alt+C", self.copy_fx, enabled=bool(d["fx"]))
            add(
                "Paste effects\tCtrl+Alt+V",
                self.paste_fx,
                enabled=bool(getattr(self, "fx_clipboard", [])),
            )
            add("Edit curve…\tCtrl+G", self.control_points, "curve")
        menu.addSeparator()
        add("Delete\tDel", self.delete, "delete")
        return menu

    def layer_menu(self, i, pos):
        self.stop()
        self.idx = i
        self.stage.pinned = self.selected()
        self.timeline.reveal(i)
        self.refresh()
        menu = self.make_menu()
        menu.setAttribute(Qt.WA_DeleteOnClose)
        menu.popup(pos)
        self.current_menu = menu

    def center_layer(self):
        d = self.selected()
        if d:
            self.record()
            for k, v in [("x", 0), ("y", 0), ("rotation", 0), ("scale", 100)]:
                self.assign(d, k, v)
            self.refresh(False)

    def xml_file(self, path=None):
        from xml_import import show_import

        show_import(self, path)
