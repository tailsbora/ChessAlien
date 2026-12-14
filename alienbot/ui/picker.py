"""Full-screen drag-to-select region picker. Emits a *physical* pixel rectangle (absolute, as mss uses)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget


class RegionPicker(QWidget):
    picked = Signal(tuple)
    cancelled = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        self.a: QPoint | None = None
        self.b: QPoint | None = None
        self.scr = None

    def start(self):
        self.scr = QGuiApplication.screenAt(QGuiApplication.primaryScreen().geometry().center()) or QGuiApplication.primaryScreen()
        pos = self.cursor().pos()
        self.scr = QGuiApplication.screenAt(pos) or self.scr
        self.setGeometry(self.scr.geometry())
        self.showFullScreen()
        self.activateWindow()

    def mousePressEvent(self, e):
        self.a = self.b = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e):
        if self.a is not None:
            self.b = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e):
        if self.a is None:
            return
        r = QRect(self.a, e.position().toPoint()).normalized()
        self.close()
        if r.width() < 40 or r.height() < 40:
            self.cancelled.emit()
            return
        dpr = self.scr.devicePixelRatio()
        g = self.scr.geometry()
        primary = QGuiApplication.primaryScreen()
        ox, oy = g.x() * primary.devicePixelRatio(), g.y() * primary.devicePixelRatio()
        self.picked.emit((int(ox + r.x() * dpr), int(oy + r.y() * dpr), int(r.width() * dpr), int(r.height() * dpr)))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
            self.cancelled.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        f = QFont("Lexend", 15)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, 40, self.width(), 40), Qt.AlignCenter, "Drag a box around the chess board · Esc to cancel")
        if self.a is not None and self.b is not None:
            r = QRect(self.a, self.b).normalized()
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            p.fillRect(r, Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor("#47c872"), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
