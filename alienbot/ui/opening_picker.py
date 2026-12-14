"""Opening selector: a button that opens a searchable list. Only openings for the colour the user plays are listed."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ..engine import openings as ob

AUTO = "auto"


def label_for(key: str) -> str:
    o = ob.decode(key)
    return o.name if o else "Auto"


class OpeningPopup(QWidget):
    chosen = Signal(str)

    def __init__(self, theme):
        super().__init__()
        self.T = theme
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Popup)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(300, 380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self.title = QLabel("Opening")
        self.title.setObjectName("h2")
        lay.addWidget(self.title)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search openings…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.list.itemClicked.connect(self._pick)
        self.list.itemActivated.connect(self._pick)
        lay.addWidget(self.list, 1)
        self.color: bool | None = None
        self.current = AUTO
        self.search.returnPressed.connect(self._first)
        theme.changed.connect(self._restyle)
        self._restyle()

    def _restyle(self):
        s = self.T.s
        self.search.setStyleSheet(
            f"QLineEdit {{ background: {s.card2}; border: 1px solid {s.border}; border-radius: 10px; padding: 7px 10px; color: {s.text}; }}"
        )
        self.list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; }}"
            f"QListWidget::item {{ padding: 7px 10px; border-radius: 9px; color: {s.text}; }}"
            f"QListWidget::item:hover {{ background: {s.card2}; }}"
            f"QListWidget::item:selected {{ background: {s.accent}; color: {s.on_accent}; }}"
        )
        self.update()

    def open_at(self, anchor: QWidget, color: bool | None, current: str):
        self.color, self.current = color, current
        self.title.setText("Opening" + ("" if color is None else " · playing " + ("White" if color else "Black")))
        self.search.clear()
        self._fill()
        pos = anchor.mapToGlobal(anchor.rect().bottomLeft())
        self.move(pos.x(), pos.y() + 6)
        self.show()
        self.search.setFocus()

    def _fill(self, *_):
        q = self.search.text().strip().lower()
        self.list.clear()
        items = [(AUTO, "Auto · engine decides")]
        for o in ob.openings_for(self.color):
            if not q or all(w in o.name.lower() for w in q.split()):
                items.append((ob.encode(o), o.name))
        if q:
            items = [it for it in items if it[0] != AUTO] or items
        for key, text in items:
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, key)
            self.list.addItem(it)
            if key == self.current:
                self.list.setCurrentItem(it)
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)

    def _first(self):
        if self.list.count():
            self._pick(self.list.currentItem() or self.list.item(0))

    def _pick(self, item):
        if item is None:
            return
        self.chosen.emit(item.data(Qt.UserRole))
        self.hide()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(s.border), 1.5))
        p.setBrush(QColor(s.panel))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)


class OpeningButton(QWidget):
    """Rounded button: 'Opening  ·  Auto' -> click opens the searchable popup."""

    chosen = Signal(str)

    def __init__(self, theme, get_color, current=AUTO, height=34, parent=None):
        super().__init__(parent)
        self.T, self.get_color, self.current = theme, get_color, current
        self.setFixedHeight(height)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Opening to follow. Auto lets the engine decide.")
        self.popup = OpeningPopup(theme)
        self.popup.chosen.connect(self._chosen)
        theme.changed.connect(self.update)
        self._hover = False

    def set_current(self, key: str):
        self.current = key
        self.update()

    def _chosen(self, key):
        self.current = key
        self.update()
        self.chosen.emit(key)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.popup.open_at(self, self.get_color(), self.current)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(s.accent if self._hover else s.border), 1.2))
        p.setBrush(QColor(s.card2))
        p.drawRoundedRect(r, 12, 12)
        f = QFont("Lexend", 9)
        p.setFont(f)
        p.setPen(QColor(s.muted))
        p.drawText(QRectF(12, 0, 62, self.height()), Qt.AlignVCenter | Qt.AlignLeft, "Opening")
        p.setPen(QColor(s.text))
        txt = QFontMetrics(f).elidedText(label_for(self.current), Qt.ElideRight, self.width() - 62 - 40)
        p.drawText(QRectF(70, 0, self.width() - 62 - 40, self.height()), Qt.AlignVCenter | Qt.AlignLeft, txt)
        # chevron
        cx, cy = self.width() - 18, self.height() / 2
        p.setPen(QPen(QColor(s.muted), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(int(cx - 4), int(cy - 2), int(cx), int(cy + 2))
        p.drawLine(int(cx), int(cy + 2), int(cx + 4), int(cy - 2))
