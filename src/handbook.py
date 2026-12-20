"""Local, searchable reference. No browser or web connection required."""

from pathlib import Path

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)


def show_guide(parent):
    parent.stop()
    docs = Path(__file__).resolve().parents[1] / "docs"
    pages = (docs / "handbook.md").read_text(encoding="utf8").strip().split("\n## ")
    pages = [pages[0]] + ["# " + page for page in pages[1:]]
    pages += [
        (docs / name).read_text(encoding="utf8")
        for name in ("desktop-effects.md", "xml-import.md")
    ]
    dlg = QDialog(parent)
    dlg.setWindowTitle("Loopnib  /  User guide")
    dlg.resize(870, 550)
    layout = QHBoxLayout(dlg)
    nav = QListWidget()
    nav.setMinimumWidth(205)
    nav.setMaximumWidth(245)
    nav.setWordWrap(True)
    nav.setSpacing(5)
    nav.addItems([p.splitlines()[0].lstrip("# ") for p in pages])
    layout.addWidget(nav)
    body = QVBoxLayout()
    layout.addLayout(body, 1)
    bar = QHBoxLayout()
    query = QLineEdit()
    query.setPlaceholderText("Find in this chapter")
    next_match = QPushButton("Find next")
    next_match.setAutoDefault(False)
    bar.addWidget(query)
    bar.addWidget(next_match)
    body.addLayout(bar)
    view = QTextBrowser()
    view.setOpenLinks(False)
    view.setStyleSheet("QTextBrowser { padding: 14px; font-size: 14px; }")
    body.addWidget(view)

    def search():
        term = query.text().strip()
        if term and not view.find(term):
            view.moveCursor(QTextCursor.Start)
            view.find(term)

    nav.currentRowChanged.connect(lambda i: view.setMarkdown(pages[i]))
    query.returnPressed.connect(search)
    next_match.clicked.connect(search)
    nav.setCurrentRow(0)
    dlg.exec()
    dlg.deleteLater()
