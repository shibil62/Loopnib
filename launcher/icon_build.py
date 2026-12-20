"""Build the Windows icon resource from the Qt vector mark."""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

base = Path(__file__).resolve().parent
renderer = QSvgRenderer(str(base.parent / "resources/mark.svg"))
sizes = (16, 24, 32, 48, 64, 128, 256)
header = struct.pack("<HHH", 0, 1, len(sizes))
data = b""
for n in sizes:
    img = QImage(n, n, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    q = QPainter(img)
    renderer.render(q)
    q.end()
    buf = QByteArray()
    stream = QBuffer(buf)
    stream.open(QIODevice.WriteOnly)
    assert img.save(stream, "PNG")
    header += struct.pack(
        "<BBBBHHII",
        n % 256,
        n % 256,
        0,
        0,
        1,
        32,
        len(buf),
        6 + 16 * len(sizes) + len(data),
    )
    data += bytes(buf)
(base / "Loopnib.ico").write_bytes(header + data)
