"""Searchable names-only effect browser."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QStyledItemDelegate,
    QVBoxLayout,
)

from filters import groups, heavy


class CostDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        if index.data(Qt.UserRole):
            painter.save()
            painter.setPen(QColor("#ff686d"))
            font = option.font
            font.setBold(True)
            font.setPixelSize(12)
            painter.setFont(font)
            painter.drawText(
                option.rect.adjusted(0, 2, -10, 0), Qt.AlignTop | Qt.AlignRight, "!"
            )
            painter.restore()


ALIASES = {
    "Shape Mask": "include exclude black bars letterbox cinema border",
    "Color correction": "brightness contrast",
    "Hue rotate": "hue shift",
    "Exposure": "gamma",
    "Edges": "find edges",
    "Halftone": "halftone dots",
    "Twirl": "swirl",
    "Wave": "wave warp",
    "Luma matte": "luma key",
    "Film grain": "noise",
    "Prismatic Glass": "omino glass",
    "Diffusion": "omino diffusion",
}


def names_for(d):
    for group, names in groups.items():
        if group == "Text" and d["kind"] != "Text":
            continue
        for name in names:
            if name in ("Drawing Progress", "Stroke Taper") and d["kind"] not in (
                "Drawing",
                "Vector",
            ):
                continue
            yield group, name


def choose(parent, d):
    dlg = QDialog(parent)
    dlg.setWindowTitle("Add effect")
    dlg.resize(425, 510)
    layout = QVBoxLayout(dlg)
    search = QLineEdit()
    search.setPlaceholderText("Search effects")
    layout.addWidget(search)
    category = QComboBox()
    mapping = dict((name, group) for group, name in names_for(d))
    category.addItems(["All categories", *dict.fromkeys(mapping.values())])
    layout.addWidget(category)
    names = QListWidget()
    names.setStyleSheet(
        "QListWidget::item {padding:6px} QListWidget::item:selected {background:#555558;color:white}"
    )
    layout.addWidget(names)
    names.setItemDelegate(CostDelegate(names))
    layout.addWidget(
        QLabel(
            "<b style='color:#ff686d'>!</b> &nbsp; Resource heavy · preview may slow down"
        )
    )
    btn = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    btn.button(QDialogButtonBox.Ok).setText("Add effect")
    btn.accepted.connect(dlg.accept)
    btn.rejected.connect(dlg.reject)
    layout.addWidget(btn)

    def update():
        names.clear()
        previous = None
        first = None
        for name, group in mapping.items():
            if category.currentIndex() and category.currentText() != group:
                continue
            if (
                search.text().strip().casefold()
                not in (group + " " + name + " " + ALIASES.get(name, "")).casefold()
            ):
                continue
            if previous != group:
                title = QListWidgetItem(group.upper())
                title.setFlags(Qt.NoItemFlags)
                font = title.font()
                font.setBold(True)
                title.setFont(font)
                names.addItem(title)
                previous = group
            item = QListWidgetItem(name)
            if name in heavy:
                item.setData(Qt.UserRole, True)
                item.setToolTip("Resource heavy · preview may slow down")
            names.addItem(item)
            if first is None:
                first = item
        if first is not None:
            names.setCurrentItem(first)
        btn.button(QDialogButtonBox.Ok).setEnabled(first is not None)

    category.currentTextChanged.connect(update)
    search.textChanged.connect(update)
    names.itemDoubleClicked.connect(lambda item: dlg.accept())
    update()
    search.setFocus()
    try:
        if dlg.exec() and names.currentItem():
            return names.currentItem().text()
    finally:
        dlg.deleteLater()
