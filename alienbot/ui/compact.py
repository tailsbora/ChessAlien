"""Tiny top-right pill shown while the app is minimised: elo selector, colour cycle, expand, close."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
import chess
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .opening_picker import OpeningButton
from .widgets import IconButton, Toggle

PILL_W, BAR_H = 300, 52
SUB_H = 124
GAP = 6
PILL_H = BAR_H + GAP + SUB_H  # whole floating widget: top bar + detected-board sub-section

STATUS = {
    "mymove": "Your move",
    "opponent": "Opponent's turn",
    "need_opponent": "Set opponent rating",
    "turn_unknown": "Make a move to sync",
    "syncing": "Reading the board…",
    "searching": "Looking for a board…",
    "idle": "Not scanning",
    "gameover": "Game over",
    "no_model": "No engine available",
}


class EloStepper(QWidget):
    changed = Signal(int)

    def __init__(self, theme, elo, parent=None):
        super().__init__(parent)
        self.T = theme
        self.elo = elo
        self.setFixedSize(118, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Opponent rating (scroll or click the arrows)")
        theme.changed.connect(self.update)

    def set_elo(self, v):
        self.elo = max(400, min(3500, v))
        self.update()

    def _step(self, d):
        n = max(400, min(3500, self.elo + d * 100))
        if n != self.elo:
            self.elo = n
            self.changed.emit(n)
            self.update()

    def mousePressEvent(self, e):
        if e.position().x() < 30:
            self._step(-1)
        elif e.position().x() > self.width() - 30:
            self._step(1)

    def wheelEvent(self, e):
        self._step(1 if e.angleDelta().y() > 0 else -1)

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(s.card2))
        p.drawRoundedRect(self.rect(), 12, 12)
        p.setPen(QPen(QColor(s.muted), 2.2, Qt.SolidLine, Qt.RoundCap))
        for x, d in ((15, 1), (self.width() - 15, -1)):
            p.drawLine(x + 3 * d, 12, x, 18)
            p.drawLine(x, 18, x + 3 * d, 24)
        f = QFont("Lexend", 11)
        p.setFont(f)
        p.setPen(QColor(s.text))
        p.drawText(QRectF(26, 0, self.width() - 52, self.height()), Qt.AlignCenter, str(self.elo))


class CompactPill(QWidget):
    expandRequested = Signal()
    closeRequested = Signal()
    eloChanged = Signal(int)
    schemeCycle = Signal()
    openingChanged = Signal(str)
    hideRequested = Signal()
    autoplayChanged = Signal(bool)

    def __init__(self, theme, settings):
        super().__init__()
        self.T = theme
        self.S = settings
        self.my_color: bool | None = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(PILL_W, PILL_H)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(GAP)

        # ---- top bar: elo, colours, expand, close
        bar = QWidget()
        bar.setFixedHeight(BAR_H)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        self.elo = EloStepper(theme, settings.elo)
        self.elo.changed.connect(self.eloChanged)
        self.pal = IconButton(theme, "palette", "Change colour scheme", size=36, icon_size=20)
        self.pal.clicked.connect(self.schemeCycle)
        self.hid = IconButton(theme, "hide", "Hide Chess Alien (it keeps running; click the tray icon to bring it back)", size=36, icon_size=20)
        self.hid.clicked.connect(self.hideRequested)
        self.exp = IconButton(theme, "expand", "Open Chess Alien", size=36, icon_size=20)
        self.exp.clicked.connect(self.expandRequested)
        self.cls = IconButton(theme, "close", "Close", size=36, icon_size=20, danger=True)
        self.cls.clicked.connect(self.closeRequested)
        for w in (self.elo, self.pal, self.hid, self.exp, self.cls):
            lay.addWidget(w)
        root.addWidget(bar)

        # ---- sub-section: the board as Chess Alien sees it + opening selector
        sub = QWidget()
        sub.setFixedHeight(SUB_H)
        sl = QVBoxLayout(sub)
        sl.setContentsMargins(12, 12, 12, 12)
        sl.setSpacing(8)
        sl.addStretch()
        self.status = QLabel("Not scanning")
        self.status.setObjectName("muted")
        self.status.setStyleSheet("font-size: 11px;")
        self.status.setAlignment(Qt.AlignCenter)
        sl.addWidget(self.status)
        apr = QHBoxLayout()
        apr.setContentsMargins(2, 0, 2, 0)
        apl = QLabel("Auto-play")
        apl.setToolTip("Move the pieces for you (Esc stops it)")
        self.ap = Toggle(theme, settings.autoplay)
        self.ap.toggled.connect(self.autoplayChanged)
        apr.addWidget(apl)
        apr.addStretch()
        apr.addWidget(self.ap)
        sl.addLayout(apr)
        self.opening = OpeningButton(theme, lambda: self.my_color, settings.opening, height=32)
        self.opening.chosen.connect(self.openingChanged)
        sl.addWidget(self.opening)
        sl.addStretch()
        root.addWidget(sub)
        self._drag = None
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(220)
        theme.changed.connect(self.update)

    def set_state(self, st: dict):
        fen = st.get("fen")
        board = chess.Board(fen) if fen else None
        sg = st.get("sugg")
        txt = STATUS.get(st.get("status", "idle"), "")
        if st.get("status") == "mymove" and sg and board:
            try:
                txt = f"Your move · {board.san(chess.Move.from_uci(sg[3]))}" + (" · book" if st.get("book") else "")
            except ValueError:
                pass
        self.status.setText(txt)
        if board is not None and st.get("my_color") is not None:
            self.my_color = bool(st["my_color"])

    def fade_in(self):
        self.show()
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.start()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(s.border), 1.5))
        p.setBrush(QColor(s.panel))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, BAR_H - 2), 18, 18)
        p.drawRoundedRect(QRectF(1, BAR_H + GAP, self.width() - 2, SUB_H - 1), 18, 18)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None
