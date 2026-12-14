"""Vector icons, drawn directly with QPainter on a 24x24 design grid.

Everything is painted as live vectors (never scaled bitmaps), so edges stay razor sharp at any DPI, window scale or
full-screen size. One consistent look: 1.8 px round-capped strokes, no fills except tiny accents.
`paint(p, name, rect, color)` is what widgets use; `pixmap()` / `icon()` render a high-resolution copy for places that
need a bitmap (tray, window icon, QLabel).

The app logo is a chess pawn outline with a pair of alien horns, one continuous gradient stroke, no fill.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGradient, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

SW = 1.8  # stroke width on the 24 grid


def _pen(color, w=SW):
    p = QPen(QColor(color), w)
    p.setCapStyle(Qt.RoundCap)
    p.setJoinStyle(Qt.RoundJoin)
    return p


def _nofill(p):
    p.setBrush(Qt.NoBrush)


def _fill(p, c):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(c))


# ----------------------------------------------------------------------------------------------- logo
def _logo_path() -> QPainterPath:
    """Pawn outline + alien horns as ONE closed, smooth contour on a 64x64 grid (mirror-symmetric)."""
    # right half, from the top of the head clockwise down to the middle of the base
    start = (32.0, 16.0)
    segs = [
        ("c", (38.1, 16.0), (43.0, 20.9), (43.0, 27.0)),       # head, right side (a full round head)
        ("c", (43.0, 31.2), (40.8, 34.8), (37.5, 36.5)),       # head round to the neck
        ("c", (37.2, 37.1), (37.4, 37.8), (37.6, 38.6)),       # neck
        ("c", (40.4, 38.7), (43.4, 38.9), (44.6, 40.2)),       # collar top
        ("c", (46.4, 41.2), (45.8, 43.6), (44.0, 43.8)),       # collar edge
        ("c", (43.0, 43.9), (42.0, 44.2), (41.2, 44.6)),       # collar underside
        ("c", (41.2, 49.2), (45.4, 50.6), (47.6, 54.0)),       # body flares out to the base
        ("c", (50.4, 54.2), (52.4, 55.0), (52.4, 56.8)),       # base plate
        ("c", (52.4, 59.0), (51.4, 59.8), (49.6, 59.8)),
        ("l", (32.0, 59.8)),
    ]
    path = QPainterPath(QPointF(*start))
    pts = [start]
    for s in segs:
        if s[0] == "c":
            path.cubicTo(QPointF(*s[1]), QPointF(*s[2]), QPointF(*s[3]))
            pts.append(s[3])
        else:
            path.lineTo(QPointF(*s[1]))
            pts.append(s[1])
    # left half: the same segments mirrored (x -> 64 - x), walked backwards
    for i in range(len(segs) - 1, -1, -1):
        s, a = segs[i], pts[i]
        m = lambda q: QPointF(64.0 - q[0], q[1])
        if s[0] == "c":
            path.cubicTo(m(s[2]), m(s[1]), m(a))
        else:
            path.lineTo(m(a))
    path.closeSubpath()
    # the horns: two slim curved strokes rising from the top of the head, same gradient, same weight
    horn = QPainterPath(QPointF(36.2, 16.6))
    horn.cubicTo(QPointF(38.6, 12.6), QPointF(43.0, 10.4), QPointF(47.2, 11.0))
    horn.cubicTo(QPointF(50.6, 11.5), QPointF(53.0, 9.2), QPointF(52.4, 4.6))
    path.addPath(horn)
    mirror = QPainterPath(QPointF(64.0 - 36.2, 16.6))
    mirror.cubicTo(QPointF(64.0 - 38.6, 12.6), QPointF(64.0 - 43.0, 10.4), QPointF(64.0 - 47.2, 11.0))
    mirror.cubicTo(QPointF(64.0 - 50.6, 11.5), QPointF(64.0 - 53.0, 9.2), QPointF(64.0 - 52.4, 4.6))
    path.addPath(mirror)
    return path


_LOGO = None


def draw_logo(p: QPainter, rect: QRectF, hi: str, lo: str, width: float = 2.5, reveal: float = 1.0, glow: float = 0.0, phase: float | None = None):
    """Gradient outline logo inside `rect`. reveal 0..1 draws the contour progressively (intro animation)."""
    global _LOGO
    if _LOGO is None:
        _LOGO = _logo_path()
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    k = side / 64.0
    p.translate(rect.center().x() - 32 * k, rect.center().y() - 32 * k)
    p.scale(k, k)
    if phase is None:
        g = QLinearGradient(32, 3, 32, 60)
    else:  # light -> dark running from the top-left to the bottom-right corner, sliding that way and reflecting at the ends
        o = 128.0 * phase - 6.0
        g = QLinearGradient(o, o, o + 64.0, o + 64.0)
        g.setSpread(QGradient.ReflectSpread)
    g.setColorAt(0.0, QColor(hi))
    g.setColorAt(1.0, QColor(lo))
    path = _LOGO
    if glow > 0:
        gc = QColor(hi)
        gc.setAlphaF(0.20 * glow)
        gp = QPen(gc, width * 3.2)
        gp.setCapStyle(Qt.RoundCap)
        gp.setJoinStyle(Qt.RoundJoin)
        p.setPen(gp)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    pen = QPen(g, width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    if reveal < 0.999:  # intro animation: the contour draws itself (dash = revealed length, in pen widths)
        full = 200.0 / width
        pen.setDashPattern([max(0.001, full * reveal), full * 3])
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.restore()


# ----------------------------------------------------------------------------------------------- icons
def _play(p, c):
    """Play tab: a rounded play triangle inside a ring."""
    p.setPen(_pen(c))
    _nofill(p)
    p.drawEllipse(QPointF(12, 12), 9.2, 9.2)
    tri = QPainterPath()
    tri.moveTo(10.0, 8.4)
    tri.cubicTo(10.0, 7.9, 10.5, 7.7, 10.9, 7.95)
    tri.lineTo(15.7, 11.1)
    tri.cubicTo(16.1, 11.4, 16.1, 12.0, 15.7, 12.3)
    tri.lineTo(10.9, 15.45)
    tri.cubicTo(10.5, 15.7, 10.0, 15.5, 10.0, 15.0)
    tri.closeSubpath()
    p.setPen(_pen(c, 1.6))
    p.drawPath(tri)


def _capture(p, c):
    p.setPen(_pen(c))
    _nofill(p)
    L, R, T, B, k = 3.6, 20.4, 3.6, 20.4, 5.0
    for (x, y, dx, dy) in ((L, T, 1, 1), (R, T, -1, 1), (L, B, 1, -1), (R, B, -1, -1)):
        path = QPainterPath(QPointF(x, y + dy * k))
        path.lineTo(x, y + dy * 1.6)
        path.quadTo(x, y, x + dx * 1.6, y)
        path.lineTo(x + dx * k, y)
        p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.0, 3.0)
    _fill(p, c)
    p.drawEllipse(QPointF(12, 12), 0.9, 0.9)


def _brush(p, c):
    """Paint brush: slanted handle, ferrule and a teardrop of bristles."""
    p.setPen(_pen(c))
    _nofill(p)
    p.drawLine(QPointF(20.2, 3.8), QPointF(12.6, 11.4))
    f = QPainterPath()
    f.moveTo(11.4, 9.7)
    f.lineTo(14.3, 12.6)
    f.lineTo(12.6, 14.3)
    f.lineTo(9.7, 11.4)
    f.closeSubpath()
    p.drawPath(f)
    b = QPainterPath()
    b.moveTo(9.7, 14.0)
    b.cubicTo(6.6, 13.6, 5.0, 15.6, 4.7, 17.6)
    b.cubicTo(4.5, 19.2, 3.9, 19.9, 3.4, 20.3)
    b.cubicTo(6.6, 21.2, 10.4, 20.6, 11.9, 16.2)
    p.drawPath(b)


def _gear(p, c):
    """Smooth cog: 8 rounded teeth from a soft square-wave radius, plus a centre ring."""
    n, ro, ri, k = 8, 9.5, 7.6, 2.4
    path = QPainterPath()
    steps = 360
    mid, amp = (ro + ri) / 2, (ro - ri) / 2
    for i in range(steps + 1):
        a = 2 * math.pi * i / steps
        r = mid + amp * math.tanh(k * math.sin(n * a)) / math.tanh(k)
        pt = QPointF(12 + r * math.cos(a), 12 + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    p.setPen(_pen(c, 1.7))
    _nofill(p)
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.0, 3.0)


def _info(p, c):
    p.setPen(_pen(c))
    _nofill(p)
    p.drawEllipse(QPointF(12, 12), 9.2, 9.2)
    p.drawLine(QPointF(12, 11.0), QPointF(12, 16.4))
    _fill(p, c)
    p.drawEllipse(QPointF(12, 7.7), 1.2, 1.2)


def _close(p, c):
    p.setPen(_pen(c, 2.0))
    p.drawLine(QPointF(6.2, 6.2), QPointF(17.8, 17.8))
    p.drawLine(QPointF(17.8, 6.2), QPointF(6.2, 17.8))


def _minimize(p, c):
    p.setPen(_pen(c, 2.0))
    p.drawLine(QPointF(6, 12), QPointF(18, 12))


def _expand(p, c):
    p.setPen(_pen(c, 1.9))
    _nofill(p)
    p.drawRoundedRect(QRectF(5, 5, 14, 14), 4.2, 4.2)


def _fullscreen(p, c):
    p.setPen(_pen(c, 1.9))
    _nofill(p)
    for (x, y, dx, dy) in ((4.5, 4.5, 1, 1), (19.5, 4.5, -1, 1), (4.5, 19.5, 1, -1), (19.5, 19.5, -1, -1)):
        path = QPainterPath(QPointF(x, y + dy * 5))
        path.lineTo(x, y + dy * 1.2)
        path.quadTo(x, y, x + dx * 1.2, y)
        path.lineTo(x + dx * 5, y)
        p.drawPath(path)


def _restore(p, c):
    p.setPen(_pen(c, 1.9))
    _nofill(p)
    p.drawRoundedRect(QRectF(4.5, 8.5, 11, 11), 2.8, 2.8)
    back = QPainterPath(QPointF(8.5, 8.5))
    back.lineTo(8.5, 7.2)
    back.quadTo(8.5, 4.5, 11.2, 4.5)
    back.lineTo(16.8, 4.5)
    back.quadTo(19.5, 4.5, 19.5, 7.2)
    back.lineTo(19.5, 12.8)
    back.quadTo(19.5, 15.5, 16.8, 15.5)
    back.lineTo(15.5, 15.5)
    p.drawPath(back)


def _palette(p, c):
    p.setPen(_pen(c))
    _nofill(p)
    path = QPainterPath()
    path.moveTo(12, 3.4)
    path.cubicTo(6.9, 3.4, 3.2, 7.1, 3.2, 11.7)
    path.cubicTo(3.2, 16.4, 7.1, 20.6, 12, 20.6)
    path.cubicTo(13.7, 20.6, 14.0, 19.1, 13.1, 17.9)
    path.cubicTo(12.2, 16.6, 13.0, 15.1, 14.7, 15.1)
    path.lineTo(17.0, 15.1)
    path.cubicTo(19.3, 15.1, 20.8, 13.5, 20.8, 11.2)
    path.cubicTo(20.8, 6.8, 17, 3.4, 12, 3.4)
    p.drawPath(path)
    _fill(p, c)
    for (x, y) in ((7.6, 11.2), (10.2, 7.5), (14.6, 7.6)):
        p.drawEllipse(QPointF(x, y), 1.25, 1.25)


def _eye(p, c):
    p.setPen(_pen(c))
    _nofill(p)
    path = QPainterPath()
    path.moveTo(2.6, 12)
    path.cubicTo(6.2, 5.8, 17.8, 5.8, 21.4, 12)
    path.cubicTo(17.8, 18.2, 6.2, 18.2, 2.6, 12)
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.0, 3.0)


def _hide(p, c):
    _eye(p, c)
    p.setPen(_pen(c, 2.0))
    p.drawLine(QPointF(4.6, 19.4), QPointF(19.4, 4.6))


def _check(p, c):
    p.setPen(_pen(c, 2.4))
    path = QPainterPath(QPointF(5.2, 12.6))
    path.lineTo(10, 17.2)
    path.lineTo(18.8, 7.4)
    p.drawPath(path)


def _chev(p, c):
    p.setPen(_pen(c, 2.2))
    path = QPainterPath(QPointF(9, 6))
    path.lineTo(15, 12)
    path.lineTo(9, 18)
    p.drawPath(path)


def _chev_l(p, c):
    p.setPen(_pen(c, 2.2))
    path = QPainterPath(QPointF(15, 6))
    path.lineTo(9, 12)
    path.lineTo(15, 18)
    p.drawPath(path)


def _logo_mono(p, c):
    draw_logo(p, QRectF(0, 0, 24, 24), c, c, width=1.5)


DRAW = {
    "alien": _play, "play": _play, "capture": _capture, "brush": _brush, "gear": _gear, "info": _info, "close": _close,
    "minimize": _minimize, "expand": _expand, "fullscreen": _fullscreen, "restore": _restore, "palette": _palette,
    "eye": _eye, "hide": _hide, "check": _check, "next": _chev, "prev": _chev_l, "logo": _logo_mono,
}


def paint(p: QPainter, name: str, rect: QRectF, color) -> None:
    """Draw icon `name` as live vectors into `rect` (the 24x24 design grid is scaled to the rect)."""
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    k = min(rect.width(), rect.height()) / 24.0
    p.translate(rect.center().x() - 12 * k, rect.center().y() - 12 * k)
    p.scale(k, k)
    DRAW[name](p, color)
    p.restore()


def pixmap(name: str, color: str, size: int = 24, dpr: float = 4.0) -> QPixmap:
    """High-resolution bitmap (default 4x) for the few places that need one."""
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    paint(p, name, QRectF(0, 0, size, size), color)
    p.end()
    return pm


def icon(name: str, color: str, size: int = 24) -> QIcon:
    return QIcon(pixmap(name, color, size))


def logo_pixmap(size: int, hi: str, lo: str, dpr: float = 4.0, width: float = 2.5, glow: float = 0.0) -> QPixmap:
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_logo(p, QRectF(0, 0, size, size), hi, lo, width, glow=glow)
    p.end()
    return pm


def logo_icon(hi: str = "#9bf5b6", lo: str = "#1d7a3e", size: int = 64) -> QIcon:
    return QIcon(logo_pixmap(size, hi, lo))
