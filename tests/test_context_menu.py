import unittest

import test_desktop as ui
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from model import layer


class ContextHighlight(unittest.TestCase):
    setUp = ui.Desktop.setUp
    tearDown = ui.Desktop.tearDown

    def test_mouse_wheel_and_keyboard(self):
        w = self.w
        for kind in ("Video", "Image", "Audio"):
            d = layer(kind, w.p)
            d.update(path="media", audio=kind != "Image")
            w.p["layers"] = [d]
            w.idx = 0
            menu = w.make_menu()
            menu.popup(QPoint(30, 30))
            ui.app.processEvents()
            first, second = menu.actions()[:2]

            def color(action):
                rect = menu.actionGeometry(action)
                return (
                    menu.grab()
                    .toImage()
                    .pixelColor(rect.right() - 9, rect.center().y())
                    .name()
                )

            QTest.mouseMove(menu, menu.actionGeometry(first).center())
            ui.app.processEvents()
            self.assertEqual(color(first), "#505056")
            self.assertEqual(color(second), "#252528")
            pt = menu.actionGeometry(second).center()
            event = QWheelEvent(
                QPointF(pt),
                QPointF(menu.mapToGlobal(pt)),
                QPoint(),
                QPoint(0, -120),
                Qt.NoButton,
                Qt.NoModifier,
                Qt.NoScrollPhase,
                False,
            )
            ui.app.sendEvent(menu, event)
            self.assertEqual(menu.activeAction(), second)
            self.assertEqual(color(second), "#505056")
            self.assertEqual(color(first), "#252528")
            QTest.keyClick(menu, Qt.Key_Up)
            self.assertEqual(color(first), "#505056")
            disabled = next(a for a in menu.actions() if not a.isEnabled())
            QTest.mouseMove(menu, menu.actionGeometry(disabled).center())
            self.assertEqual(color(disabled), "#252528")
            self.assertEqual(len(w.p["layers"]), 1)
            menu.close()
            menu.deleteLater()
            ui.app.processEvents()

    def test_long_menu(self):
        w = self.w
        w.p["layers"] = [layer("Rectangle", w.p)]
        w.idx = 0
        menu = w.make_menu()
        for number in range(150):
            menu.addAction(f"Extra {number}")
        menu.popup(QPoint(15, 10))
        ui.app.processEvents()
        pt = QPoint(90, menu.height() // 2)
        QTest.mouseMove(menu, pt)
        before = menu.actionAt(pt)
        for _ in range(3):
            ui.app.sendEvent(
                menu,
                QWheelEvent(
                    QPointF(pt),
                    QPointF(menu.mapToGlobal(pt)),
                    QPoint(),
                    QPoint(0, -120),
                    Qt.NoButton,
                    Qt.NoModifier,
                    Qt.NoScrollPhase,
                    False,
                ),
            )
            ui.app.processEvents()
        self.assertNotEqual(before, menu.actionAt(pt))
        self.assertEqual(menu.actionAt(pt), menu.activeAction())
        menu.close()
