"""Small themed pop-up asking for the opponent's rating when a new game starts."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .widgets import EloSlider


class OpponentDialog(QWidget):
    finished_with = Signal(object)  # int | None

    def __init__(self, theme, elo: int):
        super().__init__()
        self.T = theme
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(300, 264)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(10)
        t = QLabel("New game detected")
        t.setObjectName("h1")
        t.setStyleSheet("font-size: 16px; font-weight: 500;")
        lay.addWidget(t)
        q = QLabel("Opponent's rating?")
        q.setObjectName("muted")
        lay.addWidget(q)
        self.slider = EloSlider(theme, elo)
        lay.addWidget(self.slider)
        lay.addStretch()
        row = QHBoxLayout()
        skip = QPushButton("Keep " + str(elo)); skip.setStyleSheet("padding: 9px 10px;")
        skip.clicked.connect(lambda: self._done(None))
        go = QPushButton("Start")
        go.setObjectName("primary"); go.setStyleSheet("padding: 12px 10px;")
        go.clicked.connect(lambda: self._done(self.slider.value()))
        for b in (skip, go):
            b.setCursor(Qt.PointingHandCursor)
        row.addWidget(skip)
        row.addWidget(go, 1)
        lay.addLayout(row)
        self._sent = False

    def popup(self):
        # exactly where the corner block lives: top-right, right under the pill's top bar
        from .compact import BAR_H, GAP

        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - self.width() - 15, scr.top() + 16 + BAR_H + GAP)
        self.show()
        self.raise_()
        self.activateWindow()

    def _done(self, v):
        if self._sent:
            return
        self._sent = True
        self.close()
        self.finished_with.emit(v)

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(s.border), 1.5))
        p.setBrush(QColor(s.panel))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20, 20)

    def closeEvent(self, e):
        if not self._sent:
            self._sent = True
            self.finished_with.emit(None)
        e.accept()
