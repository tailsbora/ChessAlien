"""Move-quality badges (the round icons of a game review) painted as live vectors."""
from __future__ import annotations

import math
import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

COLORS = {
    "brilliant": "#1baca6", "great": "#5c8bb0", "best": "#96bc4b", "excellent": "#96bc4b", "good": "#95b776", "book": "#a88865",
    "inaccuracy": "#f7c631", "mistake": "#ffa459", "miss": "#ff7769", "blunder": "#ca3431",
}
TEXT_COLORS = {  # colour of the move text in the list
    "brilliant": "#1baca6", "great": "#5c8bb0", "inaccuracy": "#e0b020", "mistake": "#ffa459", "miss": "#ff7769", "blunder": "#ca3431",
}
GLYPH = {"brilliant": "!!", "great": "!", "inaccuracy": "?!", "mistake": "?", "blunder": "??"}


def _star(cx, cy, r):
    path = QPainterPath()
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pt = QPointF(cx + rr * math.cos(a), cy + rr * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


_PM: dict = {}
_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "badges")


def _image(cls: str):
    if cls not in _PM:
        pm = QPixmap(os.path.join(_DIR, cls + ".png"))
        _PM[cls] = None if pm.isNull() else pm
    return _PM[cls]


def paint_badge(p: QPainter, cls: str, rect: QRectF):
    """Round badge filling `rect` (a square): the bundled artwork, or a painted vector if the file is missing."""
    pm = _image(cls)
    if pm is not None:
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        d = min(rect.width(), rect.height())
        tgt = QRectF(rect.center().x() - d / 2, rect.center().y() - d / 2, d, d)
        p.drawPixmap(tgt, pm, QRectF(pm.rect()))
        p.restore()
        return
    _paint_vector_badge(p, cls, rect)


def _paint_vector_badge(p: QPainter, cls: str, rect: QRectF):
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    d = min(rect.width(), rect.height())
    c = rect.center()
    col = QColor(COLORS.get(cls, "#888888"))
    p.setPen(Qt.NoPen)
    shade = QColor(0, 0, 0, 55)
    p.setBrush(shade)
    p.drawEllipse(QPointF(c.x(), c.y() + d * 0.04), d / 2, d / 2)
    p.setBrush(col)
    p.drawEllipse(c, d / 2, d / 2)
    white = QColor("#ffffff")
    if cls in GLYPH:
        f = QFont("Lexend")
        f.setPixelSize(max(6, int(d * (0.52 if len(GLYPH[cls]) == 1 else 0.46))))
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.setPen(white)
        p.drawText(rect, Qt.AlignCenter, GLYPH[cls])
    elif cls == "best":
        p.setBrush(white)
        p.drawPath(_star(c.x(), c.y() + d * 0.02, d * 0.31))
    elif cls == "good" or cls == "excellent":
        pen = QPen(white, d * 0.11)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if cls == "good":
            path = QPainterPath(QPointF(c.x() - d * 0.2, c.y() + d * 0.01))
            path.lineTo(c.x() - d * 0.05, c.y() + d * 0.17)
            path.lineTo(c.x() + d * 0.22, c.y() - d * 0.15)
            p.drawPath(path)
        else:  # thumbs up
            p.setPen(Qt.NoPen)
            p.setBrush(white)
            k = d / 24.0
            p.translate(c.x() - 12 * k, c.y() - 12 * k)
            p.scale(k, k)
            thumb = QPainterPath(QPointF(8.0, 11.0))
            thumb.lineTo(11.2, 11.0)
            thumb.lineTo(12.6, 6.0)
            thumb.cubicTo(QPointF(12.8, 5.0), QPointF(14.4, 5.0), QPointF(14.6, 6.6))
            thumb.lineTo(14.0, 10.0)
            thumb.lineTo(17.4, 10.0)
            thumb.cubicTo(QPointF(18.6, 10.0), QPointF(19.2, 11.0), QPointF(18.9, 12.0))
            thumb.lineTo(17.7, 16.8)
            thumb.cubicTo(QPointF(17.4, 17.8), QPointF(16.8, 18.2), QPointF(15.8, 18.2))
            thumb.lineTo(8.0, 18.2)
            thumb.closeSubpath()
            p.drawPath(thumb)
            p.drawRoundedRect(QRectF(5.2, 11.0, 2.2, 7.2), 0.8, 0.8)
    elif cls == "book":
        p.setBrush(white)
        k = d / 24.0
        p.translate(c.x() - 12 * k, c.y() - 12 * k)
        p.scale(k, k)
        left = QPainterPath(QPointF(12, 8.2))
        left.cubicTo(QPointF(10.2, 6.8), QPointF(7.6, 6.6), QPointF(5.4, 7.2))
        left.lineTo(QPointF(5.4, 17.0))
        left.cubicTo(QPointF(7.6, 16.4), QPointF(10.2, 16.6), QPointF(12, 18.0))
        left.closeSubpath()
        p.drawPath(left)
        right = QPainterPath(QPointF(12, 8.2))
        right.cubicTo(QPointF(13.8, 6.8), QPointF(16.4, 6.6), QPointF(18.6, 7.2))
        right.lineTo(QPointF(18.6, 17.0))
        right.cubicTo(QPointF(16.4, 16.4), QPointF(13.8, 16.6), QPointF(12, 18.0))
        right.closeSubpath()
        p.drawPath(right)
    elif cls == "miss":
        pen = QPen(white, d * 0.11)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        a = d * 0.17
        p.drawLine(QPointF(c.x() - a, c.y() - a), QPointF(c.x() + a, c.y() + a))
        p.drawLine(QPointF(c.x() + a, c.y() - a), QPointF(c.x() - a, c.y() + a))
    p.restore()


class BadgeIcon(QWidget):
    def __init__(self, cls: str, size: int = 18, parent=None):
        super().__init__(parent)
        self.cls = cls
        self.setFixedSize(size, size)

    def paintEvent(self, e):
        p = QPainter(self)
        paint_badge(p, self.cls, QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))
