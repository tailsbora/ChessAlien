"""Transparent, click-through window drawn over the board."""
from __future__ import annotations

import chess
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget


def physical_to_logical(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
    """Convert a physical-pixel rectangle (mss) into Qt logical coordinates."""
    screens = QGuiApplication.screens()
    primary = QGuiApplication.primaryScreen()
    best = primary
    for s in screens:
        dpr = s.devicePixelRatio()
        g = s.geometry()
        # physical extent of this screen assuming its logical origin scaled by the primary's dpr
        px0 = g.x() * primary.devicePixelRatio()
        py0 = g.y() * primary.devicePixelRatio()
        if px0 <= x < px0 + g.width() * dpr and py0 <= y < py0 + g.height() * dpr:
            best = s
            break
    dpr = best.devicePixelRatio()
    g = best.geometry()
    ox = g.x() * primary.devicePixelRatio()
    oy = g.y() * primary.devicePixelRatio()
    return int(g.x() + (x - ox) / dpr), int(g.y() + (y - oy) / dpr), int(round(w / dpr)), int(round(h / dpr))


def draw_percent(p: QPainter, r: QRectF, pct: float):
    """Bold white Lexend percentage, centred in the target tile and sized to span it. No outline, no shadow."""
    from PySide6.QtGui import QFontMetricsF

    c = r.width()
    txt = f"{pct:.0f}%"
    f = QFont("Lexend", 1)
    f.setWeight(QFont.Bold)
    f.setPixelSize(100)
    fm = QFontMetricsF(f)
    px = 100 * 0.94 * c / max(1.0, fm.horizontalAdvance(txt))
    px = min(px, 100 * 0.8 * c / max(1.0, fm.height()))
    f.setPixelSize(max(9, int(px)))
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(r, Qt.AlignCenter, txt)


class Overlay(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.S = settings
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.capture_hidden = False  # set by capture_guard.Guard when Windows excluded us from screen capture
        self.flipped = False
        self.frm = self.to = None
        self.pct = 0.0
        self.path: list[int] = []

    def set_region(self, x: int, y: int, size: int):
        lx, ly, lw, lh = physical_to_logical(x, y, size, size)
        self.setGeometry(lx, ly, lw, lh)

    def showEvent(self, e):
        from .capture_guard import exclude

        self.capture_hidden = exclude(self)  # (re)apply on every show: recordings must never contain the highlight
        super().showEvent(e)

    def show_move(self, frm: int, to: int, pct: float, flipped: bool):
        self.frm, self.to, self.pct, self.flipped = frm, to, pct, flipped
        self.path = list(chess.SquareSet(chess.between(frm, to))) if self.S.show_path else []
        self.show()
        self.raise_()
        self.update()

    def clear(self):
        if self.frm is not None:
            self.frm = self.to = None
            self.path = []
            self.hide()

    def tints(self) -> dict[int, tuple[tuple[int, int, int], float]]:
        """Squares currently tinted (for un-blending the capture) -> (rgb, alpha)."""
        if self.frm is None or not self.isVisible() or self.capture_hidden:
            return {}  # invisible to capture: nothing to un-blend
        a = self.S.overlay_alpha
        out = {}
        for sq in self.path:
            out[sq] = (self._rgb(self.S.path_color), a)
        out[self.frm] = (self._rgb(self.S.from_color), a)
        out[self.to] = (self._rgb(self.S.dest_color), a)
        return out

    @staticmethod
    def _rgb(hexcolor: str):
        c = QColor(hexcolor)
        return c.red(), c.green(), c.blue()

    def badge_square(self) -> int | None:
        return self.to if (self.frm is not None and self.S.show_percent and not self.capture_hidden) else None

    def _cell(self, sq: int) -> QRectF:
        c = self.width() / 8
        f, r = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - f, r) if self.flipped else (f, 7 - r)
        return QRectF(col * c, row * c, c, c)

    def paintEvent(self, e):
        if self.frm is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        a = self.S.overlay_alpha
        p.setPen(Qt.NoPen)
        for sq in self.path:
            col = QColor(self.S.path_color)
            col.setAlphaF(a)
            p.fillRect(self._cell(sq), col)
        col = QColor(self.S.from_color)
        col.setAlphaF(a)
        p.fillRect(self._cell(self.frm), col)
        col = QColor(self.S.dest_color)
        col.setAlphaF(a)
        p.fillRect(self._cell(self.to), col)
        if self.S.show_percent:
            r = self._cell(self.to)
            c = r.width()
            draw_percent(p, r, self.pct)
