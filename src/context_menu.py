"""Keep the highlighted command aligned with the pointer as a menu scrolls."""

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QMenu


class ContextMenu(QMenu):
    def wheelEvent(self, event):
        super().wheelEvent(event)
        # Native hover hit testing avoids setActiveAction scrolling a second time.
        move = QMouseEvent(
            QEvent.MouseMove,
            event.position(),
            event.globalPosition(),
            Qt.NoButton,
            event.buttons(),
            event.modifiers(),
        )
        self.mouseMoveEvent(move)
        event.accept()
