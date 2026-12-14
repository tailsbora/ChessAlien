"""Reusable styled widgets."""
from __future__ import annotations

import math

import chess
from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QRegularExpression, QSequentialAnimationGroup, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QAbstractButton, QColorDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import icons


class Card(QFrame):
    def __init__(self, parent=None, name="card"):
        super().__init__(parent)
        self.setObjectName(name)


class IconButton(QAbstractButton):
    """Flat icon button. `tab=True` gives the sidebar look with an accent indicator when checked."""

    def __init__(self, theme, icon_name: str, tip: str = "", size=44, icon_size=24, tab=False, danger=False, parent=None):
        super().__init__(parent)
        self.T, self.icon_name, self.tab, self.danger = theme, icon_name, tab, danger
        self.icon_size = icon_size
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setCheckable(tab)
        self._hover = 0.0
        self._chk = 1.0 if (tab and self.isChecked()) else 0.0
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(130)
        self._canim = QPropertyAnimation(self, b"chk", self)
        self._canim.setDuration(220)
        self._canim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._on_toggled)
        theme.changed.connect(self.update)

    def _on_toggled(self, on):
        if not self.tab:
            return
        self._canim.stop()
        self._canim.setEndValue(1.0 if on else 0.0)
        self._canim.start()

    def get_chk(self):
        return self._chk

    def set_chk(self, v):
        self._chk = v
        self.update()

    chk = Property(float, get_chk, set_chk)

    def get_hover(self):
        return self._hover

    def set_hover(self, v):
        self._hover = v
        self.update()

    hover = Property(float, get_hover, set_hover)

    def enterEvent(self, e):
        self._anim.stop()
        self._anim.setEndValue(1.0)
        self._anim.start()

    def leaveEvent(self, e):
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        k = self._chk if self.tab else 0.0
        if self.danger:
            bgc = QColor(s.danger)
            bgc.setAlphaF(0.9 * self._hover)
            col = QColor("#ffffff") if self._hover > 0.5 else QColor(s.muted)
        else:
            idle = QColor(s.card2)
            idle.setAlphaF(0.9 * self._hover)
            on = QColor(s.accent)
            bgc = QColor(
                int(idle.red() + (on.red() - idle.red()) * k), int(idle.green() + (on.green() - idle.green()) * k),
                int(idle.blue() + (on.blue() - idle.blue()) * k), int(idle.alpha() + (255 - idle.alpha()) * k),
            )
            a, b, h = QColor(s.muted), QColor(s.on_accent), QColor(s.text if self._hover > 0.4 else s.muted)
            base = h
            col = QColor(int(base.red() + (b.red() - base.red()) * k), int(base.green() + (b.green() - base.green()) * k), int(base.blue() + (b.blue() - base.blue()) * k))
        p.setPen(Qt.NoPen)
        top = r
        if k > 0.01:  # darker "base" under the selected tab: the full rounded shape, with the lighter face lifted off it
            e_ = QColor(s.accent_dark)
            e_.setAlphaF(k)
            p.setBrush(e_)
            p.drawRoundedRect(r, 14, 14)
            top = r.adjusted(0, 0, 0, -5.0 * k)
        p.setBrush(bgc)
        p.drawRoundedRect(top, 14, 14)
        sz = self.icon_size
        lift = 2.5 * k + (-0.6 * self._hover if not self.tab else 0.0)
        icons.paint(p, self.icon_name, QRectF((self.width() - sz) / 2, (self.height() - sz) / 2 - lift, sz, sz), col)


class Toggle(QAbstractButton):
    def __init__(self, theme, checked=False, parent=None):
        super().__init__(parent)
        self.T = theme
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"pos_", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._go)
        theme.changed.connect(self.update)

    def _go(self, on):
        self._anim.stop()
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def get_pos(self):
        return self._pos

    def set_pos(self, v):
        self._pos = v
        self.update()

    pos_ = Property(float, get_pos, set_pos)

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        off, on = QColor(s.border), QColor(s.accent)
        t = self._pos
        col = QColor(int(off.red() + (on.red() - off.red()) * t), int(off.green() + (on.green() - off.green()) * t), int(off.blue() + (on.blue() - off.blue()) * t))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(self.rect(), 13, 13)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(13 + 20 * t, 13), 9, 9)


class ColorButton(QPushButton):
    colorChanged = Signal(str)

    def __init__(self, theme, color: str, parent=None):
        super().__init__(parent)
        self.T = theme
        self._c = color
        self.setFixedSize(54, 34)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._pick)
        theme.changed.connect(self.update)

    def color(self):
        return self._c

    def setColor(self, c: str):
        self._c = c
        self.update()

    def _pick(self):
        col = QColor(self._c)
        dlg = QColorDialog(col, self.window())
        dlg.setOption(QColorDialog.ShowAlphaChannel, False)
        if dlg.exec():
            self._c = dlg.selectedColor().name()
            self.colorChanged.emit(self._c)
            self.update()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -3)
        p.setPen(QPen(QColor(s.border), 2))
        p.setBrush(QColor(self._c))
        p.drawRoundedRect(r, 10, 10)


class Segmented(QWidget):
    """Fully rounded pill selector with a sliding highlight."""

    changed = Signal(str)

    def __init__(self, theme, options: list[tuple[str, str]], current: str, parent=None):
        super().__init__(parent)
        self.T = theme
        self.opts = list(options)
        self.cur = current
        self.setFixedHeight(40)
        self.setCursor(Qt.PointingHandCursor)
        self._x = float(self._index())
        self._anim = QPropertyAnimation(self, b"slide", self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        theme.changed.connect(self.update)

    def _index(self) -> int:
        for i, (k, _) in enumerate(self.opts):
            if k == self.cur:
                return i
        return 0

    def get_slide(self):
        return self._x

    def set_slide(self, v):
        self._x = v
        self.update()

    slide = Property(float, get_slide, set_slide)

    def set_options(self, options, current):
        self.opts, self.cur = list(options), current
        self._x = float(self._index())
        self.updateGeometry()
        self.update()

    def setCurrent(self, key: str):
        self.cur = key
        self._x = float(self._index())
        self.update()

    def sizeHint(self):
        return QSize(max(110 * len(self.opts), 110), 40)

    def mousePressEvent(self, e):
        w = self.width() / max(1, len(self.opts))
        i = max(0, min(len(self.opts) - 1, int(e.position().x() / w)))
        if self.opts[i][0] != self.cur:
            self.cur = self.opts[i][0]
            self._anim.stop()
            self._anim.setStartValue(self._x)
            self._anim.setEndValue(float(i))
            self._anim.start()
            self.changed.emit(self.cur)

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        p.setPen(QPen(QColor(s.border), 1))
        p.setBrush(QColor(s.card2))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), h / 2, h / 2)
        n = max(1, len(self.opts))
        w = self.width() / n
        r = QRectF(self._x * w + 3, 3, w - 6, h - 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(s.accent))
        p.drawRoundedRect(r, (h - 6) / 2, (h - 6) / 2)
        p.setFont(QFont("Lexend", 10))
        for i, (k, label) in enumerate(self.opts):
            cell = QRectF(i * w, 0, w, h)
            near = max(0.0, 1.0 - abs(self._x - i))  # text colour follows the sliding highlight
            a, b = QColor(s.muted), QColor(s.on_accent)
            c = QColor(int(a.red() + (b.red() - a.red()) * near), int(a.green() + (b.green() - a.green()) * near), int(a.blue() + (b.blue() - a.blue()) * near))
            p.setPen(c)
            p.drawText(cell, Qt.AlignCenter, label)


class Slider(QSlider):
    """Horizontal slider painted by hand: smooth pill track, round handle that grows on hover, click-to-jump."""

    def __init__(self, theme_or_none=None, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.T = theme_or_none
        self.setFixedHeight(32)
        self.setCursor(Qt.PointingHandCursor)
        self._h = 0.0
        self._ha = QPropertyAnimation(self, b"grow", self)
        self._ha.setDuration(140)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._disp = None  # value shown by the handle: glides to the real value instead of jumping
        self._va = QVariantAnimation(self)
        self._va.setEasingCurve(QEasingCurve.OutCubic)
        self._va.valueChanged.connect(self._on_disp)
        self.valueChanged.connect(self._retarget)

    def _on_disp(self, v):
        self._disp = float(v)
        self.update()

    def _retarget(self, v):
        if self._disp is None or not self.isVisible():
            self._disp = float(v)
            self.update()
            return
        self._va.stop()
        self._va.setDuration(80 if self.isSliderDown() else 260)
        self._va.setStartValue(float(self._disp))
        self._va.setEndValue(float(v))
        self._va.start()

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()  # let the page scroll when the pointer just happens to be over a slider

    def get_grow(self):
        return self._h

    def set_grow(self, v):
        self._h = v
        self.update()

    grow = Property(float, get_grow, set_grow)

    def _theme(self):
        if self.T is not None:
            return self.T
        w = self.window()
        return getattr(w, "T", None)

    def _pos_to_value(self, x):
        m = 12
        f = (x - m) / max(1.0, self.width() - 2 * m)
        return int(round(self.minimum() + max(0.0, min(1.0, f)) * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.setValue(self._pos_to_value(e.position().x()))
            self.sliderMoved.emit(self.value())
        e.accept()

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self.setValue(self._pos_to_value(e.position().x()))
            self.sliderMoved.emit(self.value())
        e.accept()

    def mouseReleaseEvent(self, e):
        self.setSliderDown(False)
        e.accept()

    def enterEvent(self, e):
        self._ha.stop()
        self._ha.setEndValue(1.0)
        self._ha.start()

    def leaveEvent(self, e):
        self._ha.stop()
        self._ha.setEndValue(0.0)
        self._ha.start()

    def paintEvent(self, e):
        T = self._theme()
        if T is None:
            return super().paintEvent(e)
        s = T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        m, cy = 12.0, self.height() / 2
        w = self.width() - 2 * m
        span = max(1, self.maximum() - self.minimum())
        shown = self._disp if self._disp is not None else self.value()
        f = max(0.0, min(1.0, (shown - self.minimum()) / span))
        track = QRectF(m, cy - 4, w, 8)
        p.setPen(QPen(QColor(s.border), 1))
        p.setBrush(QColor(s.card2))
        p.drawRoundedRect(track, 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(s.accent))
        p.drawRoundedRect(QRectF(m, cy - 4, max(8.0, w * f), 8), 4, 4)
        r = 9.0 + 1.5 * self._h + (1.5 if self.isSliderDown() else 0.0)
        hx = m + w * f
        halo = QColor(s.accent)
        halo.setAlphaF(0.22 * self._h + (0.15 if self.isSliderDown() else 0.0))
        p.setBrush(halo)
        p.drawEllipse(QPointF(hx, cy), r + 5, r + 5)
        p.setBrush(QColor(s.accent))
        p.drawEllipse(QPointF(hx, cy), r, r)
        p.setBrush(QColor(s.text))
        p.drawEllipse(QPointF(hx, cy), r - 3.2, r - 3.2)


class NumberEdit(QLineEdit):
    """Small themed typing box for a number. Enter / leaving the box commits; the text is selected on click."""

    committed = Signal(float)

    def __init__(self, theme, text="", width=64, big=False, parent=None):
        super().__init__(text, parent)
        self.T, self._big = theme, big
        self.setObjectName("numbig" if big else "num")
        self.setFixedWidth(width)
        self.setAlignment(Qt.AlignCenter)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(r"[0-9]*\.?[0-9]*"), self))
        self.setToolTip("Type a value and press Enter")
        self.editingFinished.connect(self._done)

    def _done(self):
        try:
            v = float(self.text())
        except ValueError:
            v = None
        self.committed.emit(v if v is not None else float("nan"))
        self.clearFocus()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        QTimer.singleShot(0, self.selectAll)

    def mousePressEvent(self, e):
        had = self.hasFocus()
        super().mousePressEvent(e)
        if not had:
            QTimer.singleShot(0, self.selectAll)


class ValueSlider(QWidget):
    """Smooth slider + typing box for one numeric setting. Values run lo..hi in `step`s; `decimals` > 0 gives floats."""

    valueChanged = Signal(float)

    def __init__(self, theme, lo, hi, value, step=1, suffix="", decimals=0, slider_width=170, parent=None):
        super().__init__(parent)
        self.lo, self.hi, self.step, self.decimals, self.suffix = lo, hi, step, decimals, suffix
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        self.sl = Slider(theme)
        self.sl.setRange(0, int(round((hi - lo) / step)))
        self.sl.setFixedWidth(slider_width)
        self.sl.setValue(self._idx(value))
        self.edit = NumberEdit(theme, self._fmt(self.value()), width=62)
        self.suf = QLabel(suffix.strip())
        self.suf.setObjectName("muted")
        self.suf.setFixedWidth(24)
        h.addWidget(self.sl)
        h.addWidget(self.edit)
        h.addWidget(self.suf)
        self.sl.valueChanged.connect(self._on_slider)
        self.edit.committed.connect(self._on_typed)

    def _idx(self, v):
        v = max(self.lo, min(self.hi, v))
        return int(round((v - self.lo) / self.step))

    def _fmt(self, v):
        return f"{v:.{self.decimals}f}" if self.decimals else str(int(round(v)))

    def value(self):
        v = self.lo + self.sl.value() * self.step
        return round(v, self.decimals) if self.decimals else int(round(v))

    def setValue(self, v):
        self.sl.setValue(self._idx(v))
        self.edit.setText(self._fmt(self.value()))

    def _on_slider(self, _):
        v = self.value()
        if not self.edit.hasFocus():
            self.edit.setText(self._fmt(v))
        self.valueChanged.emit(float(v))

    def _on_typed(self, v):
        if v != v:  # empty / invalid text: put the current value back
            self.edit.setText(self._fmt(self.value()))
            return
        i = self._idx(v)
        if i == self.sl.value():
            self.edit.setText(self._fmt(self.value()))  # snapped to the same step
        else:
            self.sl.setValue(i)  # glides there; _on_slider rewrites the text and emits


class EloSlider(QWidget):
    """400..3500 in steps of 100, with a big readout."""

    valueChanged = Signal(int)

    def __init__(self, theme, value=1200, max_elo=3500, parent=None):
        super().__init__(parent)
        self.T = theme
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        top = QHBoxLayout()
        self.num = NumberEdit(theme, str(value), width=130, big=True)
        self.num.committed.connect(self._typed)
        cap = QLabel("ELO")
        cap.setObjectName("muted")
        cap.setAlignment(Qt.AlignBottom)
        top.addWidget(self.num)
        top.addWidget(cap, 0, Qt.AlignBottom)
        top.addStretch()
        lay.addLayout(top)
        self.sl = Slider(theme)
        self.sl.setRange(4, max_elo // 100)
        self.sl.setValue(value // 100)
        self.sl.setPageStep(1)
        self.sl.valueChanged.connect(self._ch)
        lay.addWidget(self.sl)
        ends = QHBoxLayout()
        a, b = QLabel("400"), QLabel(str(max_elo))
        a.setObjectName("muted")
        b.setObjectName("muted")
        ends.addWidget(a)
        ends.addStretch()
        ends.addWidget(b)
        lay.addLayout(ends)

    def _ch(self, v):
        if not self.num.hasFocus():
            self.num.setText(str(v * 100))
        self.valueChanged.emit(v * 100)

    def _typed(self, v):
        if v != v:
            self.num.setText(str(self.value()))
            return
        n = max(self.sl.minimum(), min(self.sl.maximum(), int(round(v / 100.0))))
        if n == self.sl.value():
            self.num.setText(str(n * 100))
        else:
            self.sl.setValue(n)

    def value(self):
        return self.sl.value() * 100

    def setValue(self, elo):
        self.sl.blockSignals(True)
        self.sl.setValue(elo // 100)
        self.sl.blockSignals(False)
        self.num.setText(str(elo))


_GLYPH = {"p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚"}


class BoardPreview(QWidget):
    """Mini board showing the tracked position and the current suggestion."""

    def __init__(self, theme, settings, parent=None):
        super().__init__(parent)
        self.T, self.S = theme, settings
        self.board: chess.Board | None = None
        self.flipped = False
        self.sugg = None  # (from, to, percent)
        self.setMinimumSize(300, 300)
        self.radius = 14
        theme.changed.connect(self.update)

    def sizeHint(self):
        return QSize(420, 420)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return w

    def set_state(self, board, flipped, sugg):
        self.board, self.flipped, self.sugg = board, flipped, sugg
        self.update()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        ox, oy = (self.width() - side) / 2, (self.height() - side) / 2
        c = side / 8
        p.setPen(Qt.NoPen)
        from PySide6.QtGui import QPainterPath

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(ox, oy, side, side), self.radius, self.radius)
        p.setClipPath(clip)

        def cell(sq):
            f, r = chess.square_file(sq), chess.square_rank(sq)
            col, row = (7 - f, r) if self.flipped else (f, 7 - r)
            return QRectF(ox + col * c, oy + row * c, c, c)

        for sq in chess.SQUARES:
            f, r = chess.square_file(sq), chess.square_rank(sq)
            p.setBrush(QColor(s.light if (f + r) % 2 else s.dark))
            p.drawRect(cell(sq))
        if self.sugg:
            frm, to, pct = self.sugg
            a = self.S.overlay_alpha
            for sq in chess.SquareSet(chess.between(frm, to)) if self.S.show_path else []:
                col = QColor(self.S.path_color)
                col.setAlphaF(a)
                p.setBrush(col)
                p.drawRect(cell(sq))
            col = QColor(self.S.from_color)
            col.setAlphaF(a)
            p.setBrush(col)
            p.drawRect(cell(frm))
            col = QColor(self.S.dest_color)
            col.setAlphaF(a)
            p.setBrush(col)
            p.drawRect(cell(to))
        if self.board:
            from ..history.pieces import shared

            ps = shared()
            dpr = self.devicePixelRatioF()
            for sq, pc in self.board.piece_map().items():
                p.drawPixmap(cell(sq).topLeft(), ps.pixmap(pc, int(c), dpr))
        p.setClipping(False)
        if self.sugg and self.S.show_percent:
            from .overlay import draw_percent

            draw_percent(p, cell(self.sugg[1]), self.sugg[2])



def logo_colors(theme) -> tuple[str, str]:
    """Gradient ends of the logo for the current colour scheme: a light tint of the accent down to the deep accent."""
    sc = theme.s
    if QColor(sc.bg).lightness() > 140:  # light scheme: keep the stroke strong against a pale background
        return QColor(sc.accent).name(), QColor(sc.accent_dark).name()
    return QColor(sc.accent_hi).lighter(128).name(), QColor(sc.accent).darker(112).name()


class LogoMark(QWidget):
    """The pawn-with-horns logo. Draws itself in once, wiggles its horns on hover, optional slow breathing glow."""

    def __init__(self, theme, size=30, width=2.5, breathe=False, intro=True, flow=False, parent=None):
        super().__init__(parent)
        self.T, self.w_, self.breathe, self._want_intro, self.flow = theme, width, breathe, intro, flow
        self._phase = None  # None = static vertical gradient; 0..1 = diagonal gradient sliding top-left -> bottom-right
        self.setFixedSize(size, size)
        self._reveal, self._tilt, self._glow = (0.0 if intro else 1.0), 0.0, 0.0
        self.setMouseTracking(True)
        self._intro = QPropertyAnimation(self, b"reveal", self)
        self._intro.setDuration(1100)
        self._intro.setStartValue(0.0)
        self._intro.setEndValue(1.0)
        self._intro.setEasingCurve(QEasingCurve.InOutCubic)
        self._wig = QVariantAnimation(self)
        self._wig.setDuration(700)
        self._wig.setStartValue(0.0)
        self._wig.setEndValue(1.0)
        self._wig.valueChanged.connect(self._on_wig)
        self._pulse = QVariantAnimation(self)
        self._pulse.setDuration(2600)
        self._pulse.setStartValue(0.0)
        self._pulse.setEndValue(1.0)
        self._pulse.setLoopCount(-1)
        self._pulse.valueChanged.connect(self._on_pulse)
        self._flow = QVariantAnimation(self)
        self._flow.setDuration(3600)
        self._flow.setStartValue(0.0)
        self._flow.setEndValue(1.0)
        self._flow.setLoopCount(-1)
        self._flow.valueChanged.connect(self._on_flow)
        self._intro.finished.connect(self._start_flow)
        theme.changed.connect(self.update)

    def play_intro(self):
        self._intro.stop()
        self._intro.start()

    def get_reveal(self):
        return self._reveal

    def set_reveal(self, v):
        self._reveal = v
        self.update()

    reveal = Property(float, get_reveal, set_reveal)

    def _on_wig(self, t):
        self._tilt = math.sin(t * math.pi * 4) * (1 - t) * 7.0  # damped wobble, degrees
        self._glow = max(self._glow, 1.0 - t) if not self.breathe else self._glow
        self.update()

    def _start_flow(self):
        if self.flow and self.isVisible() and self._flow.state() != QVariantAnimation.Running:
            self._flow.start()

    def _on_flow(self, t):
        self._phase = float(t)
        self.update()

    def _on_pulse(self, t):
        self._glow = 0.35 + 0.65 * (0.5 - 0.5 * math.cos(t * 2 * math.pi))
        self.update()

    def showEvent(self, e):
        if self.breathe:
            self._pulse.start()
        if self._want_intro:  # the contour draws itself the first time it is shown
            self._want_intro = False
            QTimer.singleShot(220, self.play_intro)
        elif self._reveal >= 1.0:
            self._start_flow()
        super().showEvent(e)

    def hideEvent(self, e):
        self._pulse.stop()
        self._flow.stop()
        super().hideEvent(e)

    def enterEvent(self, e):
        if self._wig.state() != QVariantAnimation.Running:
            self._wig.start()

    def paintEvent(self, e):
        hi, lo = logo_colors(self.T)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() * 0.62)
        p.translate(c)
        p.rotate(self._tilt)
        p.translate(-c)
        icons.draw_logo(p, QRectF(0, 0, self.width(), self.height()), hi, lo, self.w_, reveal=self._reveal, glow=self._glow, phase=self._phase)


class FadeStack(QStackedWidget):
    """Stacked pages that cross-fade, with the page's cards rising in one after another."""

    def setCurrentIndex(self, i: int):
        if i == self.currentIndex():
            return super().setCurrentIndex(i)
        super().setCurrentIndex(i)
        page = self.currentWidget()
        if page is not None:
            cascade(page)


def cascade(page: QWidget, step: int = 55, dur: int = 320):
    """Fade the top-level cards of a page in with a small stagger (effects are removed afterwards: no paint overhead)."""
    inner = page.widget() if hasattr(page, "widget") else page
    cards = [c for c in inner.findChildren(QFrame, "card") if c.parent() is inner or c.parent().parent() is inner]
    for n, c in enumerate(cards[:10]):
        eff = QGraphicsOpacityEffect(c)
        eff.setOpacity(0.0)
        c.setGraphicsEffect(eff)
        a = QPropertyAnimation(eff, b"opacity", c)
        a.setDuration(dur)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.finished.connect(lambda c=c: c.setGraphicsEffect(None))
        QTimer.singleShot(n * step, a.start)
        c._casc = a  # keep the animation alive
