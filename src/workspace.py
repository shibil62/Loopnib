"""Local project history, font filtering and deliberate mouse-wheel edits."""

import json
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from media import CACHE


class WheelGuard(QObject):
    armed = None

    def bind(self, body):
        for kind in (QComboBox, QAbstractSpinBox):
            for box in body.findChildren(kind):
                box.setFocusPolicy(Qt.StrongFocus)
                box.installEventFilter(self)
                for edit in box.findChildren(QLineEdit):
                    edit.installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind not in (
            QEvent.MouseButtonPress,
            QEvent.FocusOut,
            QEvent.Wheel,
        ) or not isinstance(obj, QWidget):
            return False
        if obj.window() != self.parent():
            return False
        control = (
            obj.parentWidget()
            if isinstance(obj, QLineEdit)
            and isinstance(obj.parentWidget(), (QAbstractSpinBox, QComboBox))
            else obj
        )
        if kind == QEvent.MouseButtonPress:
            self.armed = (
                control if isinstance(control, (QAbstractSpinBox, QComboBox)) else None
            )
        elif kind == QEvent.FocusOut and control is self.armed:
            self.armed = None
        elif (
            kind == QEvent.Wheel
            and isinstance(control, (QAbstractSpinBox, QComboBox))
            and (control is not self.armed or not control.hasFocus())
        ):
            scroll = self.parent().scroll
            if scroll.isAncestorOf(control):
                scroll.verticalScrollBar().event(event)
                event.accept()
            else:
                event.ignore()
            return True
        return False


def fonts_panel(form, d, change):
    from PySide6.QtGui import QFontDatabase

    from art import imported

    families = sorted(set(QFontDatabase.families()) | {d["font"]}, key=str.casefold)
    search = QLineEdit()
    search.setPlaceholderText("Search fonts")
    search.setClearButtonEnabled(True)
    only = QCheckBox("Imported only")
    combo = QComboBox()
    combo.setMinimumContentsLength(9)
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)

    def update():
        names = [
            f
            for f in families
            if (not only.isChecked() or f in imported)
            and search.text().casefold() in f.casefold()
        ]
        combo.clear()
        combo.addItems(names)
        combo.setCurrentIndex(combo.findText(d["font"]))
        combo.setPlaceholderText("Choose font" if names else "No matching fonts")
        combo.setEnabled(bool(names))

    search.textChanged.connect(update)
    only.toggled.connect(update)
    combo.textActivated.connect(lambda v: change(d, "font", v))
    search.returnPressed.connect(lambda: combo.showPopup() if combo.count() else None)
    update()
    form.addRow(search)
    form.addRow(only)
    form.addRow("Font", combo)


def recent():
    try:
        data = json.loads((CACHE / "recent.json").read_text(encoding="utf8"))
        if isinstance(data, list):
            return [p for p in data if isinstance(p, str)][:32]
    except (OSError, ValueError):
        pass
    return []


def remember(path):
    if not path:
        return
    try:
        path = str(Path(path).resolve())
        paths = [path] + [p for p in recent() if p != path]
        CACHE.mkdir(exist_ok=True, parents=True)
        tmp = CACHE / "recent.tmp"
        tmp.write_text(json.dumps(paths[:32]), encoding="utf8")
        tmp.replace(CACHE / "recent.json")
    except OSError:
        pass


def projects(win):
    win.stop()
    dlg = QDialog(win)
    dlg.setWindowTitle("Projects")
    dlg.resize(590, 420)
    layout = QVBoxLayout(dlg)
    layout.addWidget(QLabel("RECENT PROJECTS   /   Double-click to open"))
    search = QLineEdit()
    search.setPlaceholderText("Filter by name or folder")
    layout.addWidget(search)
    items = QListWidget()
    layout.addWidget(items)
    for path in recent():
        f = Path(path)
        item = QListWidgetItem(
            f.stem
            + ("    •    Current" if path == win.path else "")
            + "\n"
            + str(f.parent)
        )
        item.setData(Qt.UserRole, path)
        item.setToolTip(path)
        items.addItem(item)
    if not items.count():
        layout.addWidget(QLabel("Save or open a project to add it here."))

    def filter_list(text):
        for i in range(items.count()):
            item = items.item(i)
            item.setHidden(text.casefold() not in item.data(Qt.UserRole).casefold())
        items.setCurrentRow(
            next((i for i in range(items.count()) if not items.item(i).isHidden()), -1)
        )

    search.textChanged.connect(filter_list)
    filter_list("")
    buttons = QHBoxLayout()
    layout.addLayout(buttons)

    def select(code):
        if code != 1 or items.currentItem():
            dlg.done(code)

    for title, code in [
        ("New project", 2),
        ("Browse…", 3),
        ("Import XML…", 4),
        ("Open selected", 1),
    ]:
        button = QPushButton(title)
        button.setAutoDefault(False)
        button.clicked.connect(lambda checked=False, n=code: select(n))
        buttons.addWidget(button)
    items.itemActivated.connect(lambda _: select(1))
    search.returnPressed.connect(lambda: select(1))
    code = dlg.exec()
    if code == 1:
        win.open_file(items.currentItem().data(Qt.UserRole))
    elif code == 2:
        win.settings(True)
    elif code == 3:
        win.open_file()
    elif code == 4:
        win.xml_file()
    dlg.deleteLater()
