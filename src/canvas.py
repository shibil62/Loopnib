"""Visual canvas chooser. Dimensions are always the exact pixels shown."""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

PRESETS = [
    ("Video", "HD", "16:9", 1280, 720),
    ("Video", "Full HD", "16:9", 1920, 1080),
    ("Video", "QHD", "16:9", 2560, 1440),
    ("Video", "Ultra HD", "16:9", 3840, 2160),
    ("Video", "8K UHD", "16:9", 7680, 4320),
    ("Cinema", "Scope", "2.39:1", 2390, 1000),
    ("Cinema", "Scope 2K", "2.39:1", 2048, 858),
    ("Cinema", "Scope 4K", "2.39:1", 4096, 1716),
    ("Cinema", "Anamorphic", "2.35:1", 2350, 1000),
    ("Cinema", "Wide", "2.40:1", 1920, 800),
    ("Cinema", "Flat", "1.85:1", 1998, 1080),
    ("Cinema", "Vista", "1.66:1", 1660, 1000),
    ("Cinema", "DCI 2K", "1.90:1", 2048, 1080),
    ("Cinema", "DCI 4K", "1.90:1", 4096, 2160),
    ("Cinema", "Univisium", "2:1", 2160, 1080),
    ("Cinema", "Large format", "1.43:1", 1430, 1000),
    ("Cinema", "Ultra wide", "2.76:1", 2760, 1000),
    ("Cinema", "Panorama", "21:9", 2520, 1080),
    ("Social", "Reels / Shorts", "9:16", 1080, 1920),
    ("Social", "Story HD", "9:16", 720, 1280),
    ("Social", "Vertical 4K", "9:16", 2160, 3840),
    ("Social", "Square", "1:1", 1080, 1080),
    ("Social", "Portrait", "4:5", 1080, 1350),
    ("Social", "Feed", "1.91:1", 1200, 628),
    ("Social", "Pin", "2:3", 1000, 1500),
    ("Social", "Banner", "3:1", 1500, 500),
    ("Photo", "Landscape", "3:2", 1620, 1080),
    ("Photo", "Classic", "4:3", 1440, 1080),
    ("Photo", "Portrait", "3:4", 1080, 1440),
    ("Photo", "Print", "5:4", 1350, 1080),
    ("Photo", "Square 2K", "1:1", 2048, 2048),
    ("Photo", "Wide portrait", "5:7", 1000, 1400),
    ("Display", "Laptop", "16:10", 1920, 1200),
    ("Display", "Ultrawide", "64:27", 2560, 1080),
    ("Display", "Dual wide", "32:9", 3840, 1080),
    ("Display", "Phone", "9:20", 1080, 2400),
    ("Display", "Phone tall", "9:19.5", 1080, 2340),
]


def silhouette(w, h):
    pix = QPixmap(100, 56)
    pix.fill(Qt.transparent)
    q = QPainter(pix)
    q.setRenderHint(QPainter.Antialiasing)
    k = min(92 / w, 50 / h)
    q.setBrush(QColor("#3d4045"))
    q.setPen(QPen(QColor("#d5d6d9"), 1.5))
    q.drawRoundedRect(QRectF((100 - w * k) / 2, (56 - h * k) / 2, w * k, h * k), 2, 2)
    q.end()
    return QIcon(pix)


def picker(fields):
    root = QWidget()
    col = QVBoxLayout(root)
    col.setContentsMargins(0, 0, 0, 0)
    controls = QHBoxLayout()
    group = QComboBox()
    group.addItems(["All canvases", *dict.fromkeys(t[0] for t in PRESETS)])
    current = QLabel("Custom")
    custom = QPushButton("Custom")
    swap = QPushButton("Swap dimensions")
    for b in (custom, swap):
        b.setAutoDefault(False)
    controls.addWidget(group)
    controls.addStretch()
    controls.addWidget(custom)
    controls.addWidget(swap)
    col.addLayout(controls)
    grid = QListWidget()
    grid.setObjectName("canvases")
    grid.setViewMode(QListView.IconMode)
    grid.setMovement(QListView.Static)
    grid.setResizeMode(QListView.Adjust)
    grid.setUniformItemSizes(True)
    grid.setIconSize(QSize(100, 56))
    grid.setGridSize(QSize(161, 116))
    grid.setMinimumWidth(668)
    grid.setFixedHeight(232)
    grid.setVerticalScrollMode(QListView.ScrollPerPixel)
    grid.setStyleSheet(
        "QListWidget{background:#161619} QListWidget::item{border:1px solid transparent;border-radius:6px} QListWidget::item:hover{background:#28292c} QListWidget::item:selected{border:1px solid #dfdfdf;background:#323338}"
    )
    col.addWidget(grid)
    col.addWidget(current)
    w, h = fields["w"], fields["h"]

    def manual():
        grid.clearSelection()
        current.setText(
            f"Custom    /    {w.value()} × {h.value()}    /    {w.value() / h.value():.3f}:1"
        )

    def select(item):
        if not item:
            return
        _, name, ratio, x, y = item.data(Qt.UserRole)
        w.setValue(x)
        h.setValue(y)
        item.setSelected(True)
        current.setText(f"{name}    /    {ratio}    /    {x} × {y}")

    def populate():
        grid.clear()
        chosen = None
        for entry in PRESETS:
            category, name, ratio, x, y = entry
            if group.currentIndex() and group.currentText() != category:
                continue
            item = QListWidgetItem(silhouette(x, y), f"{name}\n{ratio} · {x}×{y}")
            item.setTextAlignment(Qt.AlignCenter)
            item.setData(Qt.UserRole, entry)
            grid.addItem(item)
            if (x, y) == (w.value(), h.value()):
                chosen = item
        if chosen:
            grid.setCurrentItem(chosen)
            select(chosen)
            grid.scrollToItem(chosen)

    def swap_size():
        a, b = w.value(), h.value()
        w.setValue(b)
        h.setValue(a)
        manual()

    w.valueChanged.connect(manual)
    h.valueChanged.connect(manual)
    manual()
    populate()
    group.currentIndexChanged.connect(populate)
    grid.currentItemChanged.connect(lambda item, _: select(item))
    grid.itemClicked.connect(select)
    grid.itemActivated.connect(select)
    custom.clicked.connect(lambda: (manual(), w.setFocus(), w.selectAll()))
    swap.clicked.connect(swap_size)
    return root
