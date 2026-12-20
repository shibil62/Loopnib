"""Vector UI symbols drawn from local paths. No font or online icon service."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1] / "resources"
PATHS = {
    "marker": "M5 3h14v18l-7-5-7 5zM9 9h6m-3-3v6",
    "trimLeft": "M10 3v18M20 6h-7v12h7M2 9l5 6M7 9l-5 6",
    "trimRight": "M14 3v18M4 6h7v12H4M17 9l5 6M22 9l-5 6",
    "place": "M4 3v18M20 7h-8v10h8ZM10 12H5m3-3-3 3 3 3",
    "Vector": "M4 19C4 3 20 21 20 5M2 17h4v4H2zM18 3h4v4h-4zM4 17V5M20 7v12",
    "power": "M14 2L4 14h7l-1 8 10-13h-7Z",
    "info": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 8v1M12 12v5",
    "fx": "M4 21l4-18h10M6 11h8M12 12l8 9M20 12l-8 9",
    "transition": "M3 5h18v14H3Z M4 6l16 12 M4 18L20 6",
    "new": "M5 3h10l4 4v14H5z M14 3v5h5 M9 14h6 M12 11v6",
    "open": "M3 19V5h7l2 3h8v3 M3 19l3-8h16l-3 8Z",
    "save": "M4 3h13l4 4v14H4Z M8 3v6h8V3 M8 21v-8h9v8",
    "collect": "M3 8l9-5 9 5v9l-9 5-9-5Z M3 8l9 5 9-5 M12 13v9 M8 5l9 5",
    "import": "M12 3v12 M7 10l5 5 5-5 M4 15v5h16v-5",
    "export": "M12 16V3 M7 8l5-5 5 5 M4 15v5h16v-5",
    "settings": "M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10 M7 4h4v4H7z M13 10h4v4h-4z M7 16h4v4H7z",
    "undo": "M8 5l-5 5 5 5M3 10h11q7 0 7 9",
    "redo": "M16 5l5 5-5 5M21 10H10q-7 0-7 9",
    "start": "M5 5v14 M19 5L9 12l10 7Z",
    "play": "M6 4v16l13-8Z",
    "pause": "M8 5v14M16 5v14",
    "previous": "M15 5l-7 7 7 7",
    "next": "M9 5l7 7-7 7",
    "add": "M4 12h16M12 4v16",
    "remove": "M4 12h16",
    "cut": "M20 4L8 16 M20 20L8 8 M9 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0 M9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "copy": "M9 9h12v12H9z M15 6V3H3v12h3",
    "up": "M5 14l7-7 7 7",
    "down": "M5 10l7 7 7-7",
    "close": "M5 5l14 14 M19 5L5 19",
    "delete": "M3 6h18M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7",
    "curve": "M3 20C15 20 8 4 21 4 M3 20V5 M21 4v15 M1 5h4 M19 19h4",
    "eye": "M2 12Q12-2 22 12Q12 26 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "off": "M3 3l18 18 M3 12Q6 8 7 8 M10 6Q17 5 22 12l-3 3 M3 12q6 8 13 5",
    "Image": "M3 4h18v16H3Z M3 17l6-6 5 5 3-3 4 4 M17 9a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0",
    "Video": "M3 6h12v12H3Z M15 10l6-4v12l-6-4",
    "Audio": "M3 10v4 M7 6v12M11 3v18M15 7v10M19 9v6M22 11v2",
    "Text": "M4 8V4h16v4M12 4v16M8 20h8",
    "Drawing": "M4 15L16 3l5 5L9 20l-6 1Z M13 6l5 5M4 15l5 5",
    "Rectangle": "M4 4h16v16H4Z",
    "Ellipse": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
    "Star": "M12 2l3 7 7 1-5 5 1 7-6-4-6 4 1-7-5-5 7-1Z",
    "Triangle": "M12 3L2 20h20Z",
    "Hexagon": "M7 3h10l5 9-5 9H7l-5-9Z",
    "key": "M12 3l9 9-9 9-9-9Z",
    "keyed": "M12 3l9 9-9 9-9-9Z M12 9l3 3-3 3-3-3Z",
    "active": "M12 3l9 9-9 9-9-9Z",
    "fit": "M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6 M8 8h8v8H8Z",
    "rotate": "M19 8a8 8 0 1 0 1 7 M19 3v5h-5",
    "move": "M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3",
    "layers": "M2 7l10-5 10 5-10 5Z M2 12l10 5 10-5 M2 17l10 5 10-5",
}


@lru_cache(maxsize=160)
def icon(name, color="#e1e2e4"):
    fill = color if name in ("active", "play") else "none"
    if name == "mark":
        renderer = QSvgRenderer(str(ROOT / "mark.svg"))
    else:
        xml = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" fill="{fill}"/></svg>'
        renderer = QSvgRenderer(xml.encode())
    result = QIcon()
    for n in [16, 24, 32, 48, 64, 128, 256] if name == "mark" else [16, 20, 24, 32, 48]:
        pm = QPixmap(n, n)
        pm.fill(Qt.transparent)
        paint = QPainter(pm)
        renderer.render(paint)
        paint.end()
        result.addPixmap(pm)
    return result


def symbol(b, name, label, compact=True, ink="#e1e2e4"):
    b.setIcon(icon(name, ink))
    b.setIconSize(QSize(17, 17))
    b.setAccessibleName(label)
    b.setToolTip(label)
    b.setCursor(Qt.PointingHandCursor)
    if compact:
        b.setText("")
        b.setFixedWidth(32)
        b.setObjectName("symbol")
    return b
