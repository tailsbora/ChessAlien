"""Widgets of the game review: board with eval bar, eval graph, move list, summary and moves tabs."""
from __future__ import annotations

import chess
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ..history import analysis as an
from ..history.controller import HistoryController
from .badges import COLORS as BADGE_COLORS
from .badges import TEXT_COLORS, BadgeIcon, paint_badge

BOARD_THEMES = {
    "green": ("Green", "#ebecd0", "#739552"),
    "brown": ("Brown", "#f0d9b5", "#b58863"),
    "blue": ("Blue", "#dee3e6", "#8ca2ad"),
    "slate": ("Slate", "#d7d9de", "#6f7a8f"),
}


def fmt_eval(cp: int, signed: bool = True) -> str:
    if abs(cp) >= an.MATE_CP - 200:
        n = an.MATE_CP - abs(cp)
        return ("+" if cp > 0 else "-") + f"M{max(1, n)}"
    v = cp / 100.0
    return f"{v:+.2f}" if signed else f"{abs(v):.2f}"


def label(text, name=None, wrap=False):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    return l


# ================================================================================================ board
class ReviewBoard(QWidget):
    renameRequested = Signal()

    def __init__(self, ctl: HistoryController, theme):
        super().__init__()
        self.ctl, self.T = ctl, theme
        self.setMinimumSize(340, 340)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.boards: list[chess.Board] = [chess.Board()]
        self.moves: list[chess.Move] = []
        self.per: list[dict] | None = None
        self.evs: list[int] | None = None
        self.ply = 0
        self.flipped = False
        self.top_name, self.top_sub = "Opponent", ""
        self.bottom_name, self.bottom_sub = "You", ""
        self.top_clickable = True
        self._name_rects: list[QRectF] = []
        ctl.piecesChanged.connect(self.update)
        ctl.prefsChanged.connect(self.update)
        theme.changed.connect(self.update)

    def set_game(self, boards, moves, per, evs):
        self.boards, self.moves, self.per, self.evs = boards, moves, per, evs
        self.update()

    def set_ply(self, i):
        self.ply = max(0, min(len(self.moves), i))
        self.update()

    def _layout(self):
        w, h = self.width(), self.height()
        name_h, bar = 30, 20
        side = max(120, min(w - bar - 10, h - 2 * name_h - 6))
        x0 = bar + 10 + max(0, (w - bar - 10 - side) / 2)
        y0 = name_h + max(0, (h - 2 * name_h - side) / 2)
        return QRectF(x0, y0, side, side), QRectF(x0 - bar - 8, y0, bar, side), name_h

    def _cell(self, board: QRectF, sq: int) -> QRectF:
        c = board.width() / 8
        f, r = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - f, r) if self.flipped else (f, 7 - r)
        return QRectF(board.x() + col * c, board.y() + row * c, c, c)

    def mousePressEvent(self, e):
        for r in self._name_rects:
            if r.contains(e.position()):
                self.renameRequested.emit()
                return

    def paintEvent(self, e):
        s = self.T.s
        pr = self.ctl.prefs
        _, light, dark = BOARD_THEMES.get(pr.get("board_theme", "green"), BOARD_THEMES["green"])
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        board, bar, name_h = self._layout()
        c = board.width() / 8
        # ---- player rows
        self._name_rects = []
        f = QFont("Lexend")
        f.setPixelSize(14)
        f.setWeight(QFont.Medium)
        f2 = QFont("Lexend")
        f2.setPixelSize(12)
        for txt, sub, y, clickable in ((self.top_name, self.top_sub, board.top() - name_h + 2, self.top_clickable), (self.bottom_name, self.bottom_sub, board.bottom() + 4, False)):
            p.setFont(f)
            p.setPen(QColor(s.text))
            r = QRectF(board.left(), y, board.width(), name_h - 6)
            p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter, txt)
            tw = p.fontMetrics().horizontalAdvance(txt)
            if sub:
                p.setFont(f2)
                p.setPen(QColor(s.muted))
                p.drawText(QRectF(board.left() + tw + 8, y, 200, name_h - 6), Qt.AlignLeft | Qt.AlignVCenter, sub)
            if clickable:
                self._name_rects.append(QRectF(board.left(), y, tw + 8, name_h - 6))
        # ---- eval bar
        cp = self.evs[self.ply] if self.evs and self.ply < len(self.evs) else 0
        wpct = an.wp(cp, chess.WHITE) / 100.0 if self.evs else 0.5
        clip = QPainterPath()
        clip.addRoundedRect(bar, 4, 4)
        p.save()
        p.setClipPath(clip)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#403d39"))
        p.drawRect(bar)
        white_h = bar.height() * wpct
        p.setBrush(QColor("#ffffff"))
        if self.flipped:
            p.drawRect(QRectF(bar.x(), bar.y(), bar.width(), white_h))
        else:
            p.drawRect(QRectF(bar.x(), bar.bottom() - white_h, bar.width(), white_h))
        p.restore()
        if self.evs:
            f3 = QFont("Lexend")
            f3.setPixelSize(9)
            p.setFont(f3)
            white_ahead = cp >= 0
            at_bottom = white_ahead != self.flipped
            p.setPen(QColor("#403d39") if white_ahead else QColor("#ffffff"))
            p.drawText(QRectF(bar.x() - 4, (bar.bottom() - 16) if at_bottom else bar.top() + 2, bar.width() + 8, 14), Qt.AlignCenter, fmt_eval(cp, False))
        # ---- squares
        clipb = QPainterPath()
        clipb.addRoundedRect(board, 6, 6)
        p.save()
        p.setClipPath(clipb)
        p.setPen(Qt.NoPen)
        for sq in chess.SQUARES:
            fl, rk = chess.square_file(sq), chess.square_rank(sq)
            p.setBrush(QColor(light if (fl + rk) % 2 else dark))
            p.drawRect(self._cell(board, sq))
        last = self.moves[self.ply - 1] if self.ply > 0 else None
        if last is not None:
            hl = QColor("#f7f769")
            hl.setAlphaF(0.5)
            p.setBrush(hl)
            p.drawRect(self._cell(board, last.from_square))
            p.drawRect(self._cell(board, last.to_square))
        cf = QFont("Lexend")
        cf.setPixelSize(max(9, int(c * 0.17)))
        cf.setWeight(QFont.Medium)
        p.setFont(cf)
        for i in range(8):
            fl = 7 - i if self.flipped else i
            rk = i if self.flipped else 7 - i
            sq_l = chess.square(7 if self.flipped else 0, rk)
            p.setPen(QColor(light if (chess.square_file(sq_l) + rk) % 2 == 0 else dark))
            p.drawText(self._cell(board, sq_l).adjusted(3, 2, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(rk + 1))
            sq_b = chess.square(fl, 7 if self.flipped else 0)
            p.setPen(QColor(light if (fl + chess.square_rank(sq_b)) % 2 == 0 else dark))
            p.drawText(self._cell(board, sq_b).adjusted(0, 0, -3, -2), Qt.AlignRight | Qt.AlignBottom, "abcdefgh"[fl])
        dpr = self.devicePixelRatioF()
        for sq, pc in self.boards[self.ply].piece_map().items():
            p.drawPixmap(self._cell(board, sq).topLeft(), self.ctl.pieces.pixmap(pc, int(c), dpr))
        p.restore()
        # ---- best-move arrow (what the engine wanted instead)
        if pr.get("show_arrows", True) and self.per and self.ply > 0:
            m = self.per[self.ply - 1]
            if m["cls"] in ("inaccuracy", "mistake", "miss", "blunder") and m.get("best"):
                try:
                    bm = chess.Move.from_uci(m["best"])
                    self._arrow(p, board, bm.from_square, bm.to_square, QColor("#96bc4b"))
                except ValueError:
                    pass
        # ---- badge on the destination square
        if pr.get("show_badges", True) and self.per and self.ply > 0:
            cls = self.per[self.ply - 1]["cls"]
            r = self._cell(board, self.moves[self.ply - 1].to_square)
            d = c * 0.40
            paint_badge(p, cls, QRectF(r.right() - d * 0.7, r.top() - d * 0.3, d, d))

    def _arrow(self, p: QPainter, board: QRectF, a: int, b: int, col: QColor):
        ra, rb = self._cell(board, a).center(), self._cell(board, b).center()
        dx, dy = rb.x() - ra.x(), rb.y() - ra.y()
        L = (dx * dx + dy * dy) ** 0.5 or 1.0
        ux, uy = dx / L, dy / L
        cw = board.width() / 8
        w, head = cw * 0.17, cw * 0.38
        tip = QPointF(rb.x() - ux * cw * 0.1, rb.y() - uy * cw * 0.1)
        base = QPointF(tip.x() - ux * head, tip.y() - uy * head)
        start = QPointF(ra.x() + ux * cw * 0.25, ra.y() + uy * cw * 0.25)
        nx, ny = -uy, ux
        poly = QPolygonF([
            QPointF(start.x() + nx * w / 2, start.y() + ny * w / 2), QPointF(base.x() + nx * w / 2, base.y() + ny * w / 2),
            QPointF(base.x() + nx * head * 0.55, base.y() + ny * head * 0.55), tip,
            QPointF(base.x() - nx * head * 0.55, base.y() - ny * head * 0.55), QPointF(base.x() - nx * w / 2, base.y() - ny * w / 2),
            QPointF(start.x() - nx * w / 2, start.y() - ny * w / 2),
        ])
        col.setAlphaF(0.85)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPolygon(poly)


# ================================================================================================ eval graph
class EvalGraph(QWidget):
    plyClicked = Signal(int)

    def __init__(self, theme):
        super().__init__()
        self.T = theme
        self.setFixedHeight(84)
        self.curve: list[float] = []
        self.marks: list[tuple[int, str]] = []
        self.ply = 0
        theme.changed.connect(self.update)

    def set_data(self, evs, per):
        self.curve = [an.wp(c, chess.WHITE) for c in evs] if evs else []
        self.marks = [(i + 1, m["cls"]) for i, m in enumerate(per or []) if m["cls"] in ("brilliant", "great", "mistake", "miss", "blunder")]
        self.update()

    def set_ply(self, i):
        self.ply = i
        self.update()

    def _x(self, i):
        n = max(1, len(self.curve) - 1)
        return 6 + (self.width() - 12) * i / n

    def mousePressEvent(self, e):
        if len(self.curve) > 1:
            n = len(self.curve) - 1
            i = round((e.position().x() - 6) / max(1, self.width() - 12) * n)
            self.plyClicked.emit(max(0, min(n, i)))

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(r, 10, 10)
        p.setClipPath(clip)
        p.fillRect(r, QColor("#403d39"))
        if len(self.curve) < 2:
            p.setPen(QColor("#a09d98"))
            p.drawText(r, Qt.AlignCenter, "Analysing…")
            return
        h = r.height()
        path = QPainterPath(QPointF(self._x(0), h))
        for i, v in enumerate(self.curve):
            path.lineTo(QPointF(self._x(i), h - h * v / 100.0))
        path.lineTo(QPointF(self._x(len(self.curve) - 1), h))
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f4f4f4"))
        p.drawPath(path)
        p.setPen(QPen(QColor(120, 120, 120), 1))
        p.drawLine(QPointF(0, h / 2), QPointF(r.width(), h / 2))
        for i, cls in self.marks:
            if i < len(self.curve):
                p.setPen(QPen(QColor(0, 0, 0, 90), 1))
                p.setBrush(QColor(BADGE_COLORS.get(cls, "#fff")))
                p.drawEllipse(QPointF(self._x(i), h - h * self.curve[i] / 100.0), 3.2, 3.2)
        x = self._x(self.ply)
        p.setPen(QPen(QColor(s.accent), 2))
        p.drawLine(QPointF(x, 0), QPointF(x, h))


# ================================================================================================ move list
class MoveList(QWidget):
    plyClicked = Signal(int)
    ROW = 31

    def __init__(self, theme):
        super().__init__()
        self.T = theme
        self.sans: list[str] = []
        self.per: list[dict] | None = None
        self.ply = 0
        self.first_white = True
        theme.changed.connect(self.update)

    def set_data(self, sans, per, white_first: bool):
        self.sans, self.per, self.first_white = sans, per, white_first
        self.setFixedHeight(max(40, self._rows() * self.ROW + 8))
        self.update()

    def _rows(self):
        n = len(self.sans) + (0 if self.first_white else 1)
        return (n + 1) // 2

    def set_ply(self, i):
        self.ply = i
        self.update()

    def current_y(self) -> int:
        if self.ply <= 0:
            return 0
        k = (self.ply - 1) + (0 if self.first_white else 1)
        return (k // 2) * self.ROW

    def mousePressEvent(self, e):
        w = self.width()
        row = int(e.position().y() // self.ROW)
        col = 0 if e.position().x() < 44 + (w - 44) / 2 else 1
        k = row * 2 + col - (0 if self.first_white else 1)
        if 0 <= k < len(self.sans):
            self.plyClicked.emit(k + 1)

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        w = self.width()
        colw = (w - 44) / 2
        f = QFont("Lexend")
        f.setPixelSize(13)
        f.setWeight(QFont.Medium)
        p.setFont(f)
        for row in range(self._rows()):
            y = row * self.ROW
            if row % 2 == 0:
                p.fillRect(QRectF(0, y, w, self.ROW), QColor(128, 128, 128, 18))
            p.setPen(QColor(s.muted))
            p.drawText(QRectF(8, y, 34, self.ROW), Qt.AlignLeft | Qt.AlignVCenter, f"{row + 1}.")
            for col in range(2):
                k = row * 2 + col - (0 if self.first_white else 1)
                if not (0 <= k < len(self.sans)):
                    continue
                x = 44 + col * colw
                if k + 1 == self.ply:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(s.border))
                    p.drawRoundedRect(QRectF(x + 2, y + 3, colw - 8, self.ROW - 6), 6, 6)
                cls = self.per[k]["cls"] if self.per else None
                tx = x + 8
                if cls in BADGE_COLORS:
                    paint_badge(p, cls, QRectF(tx, y + (self.ROW - 17) / 2, 17, 17))
                    tx += 23
                p.setPen(QColor(TEXT_COLORS.get(cls, s.text)))
                p.drawText(QRectF(tx, y, colw - 30, self.ROW), Qt.AlignLeft | Qt.AlignVCenter, self.sans[k])


# ================================================================================================ summary + moves tabs
class SummaryTab(QWidget):
    startReview = Signal()
    plyClicked = Signal(int)
    ORDER = ["brilliant", "great", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder"]
    ALWAYS = ("brilliant", "great", "best", "mistake", "miss", "blunder")

    def __init__(self, theme):
        super().__init__()
        self.T = theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.graph = EvalGraph(theme)
        self.graph.plyClicked.connect(self.plyClicked)
        v.addWidget(self.graph)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        host = QWidget()
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 4, 0)
        self.note = label("", "muted", True)
        hv.addWidget(self.note)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(4, 0, 4, 0)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(5)
        hv.addWidget(self.grid_host)
        hv.addStretch()
        self.scroll.setWidget(host)
        v.addWidget(self.scroll, 1)
        self.btn = QPushButton("Start review")
        self.btn.setObjectName("primary")
        self.btn.clicked.connect(self.startReview)
        v.addWidget(self.btn)

    def _clear(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _line(self, r):
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{self.T.s.border};")
        self.grid.addWidget(sep, r, 0, 1, 4)

    def set_game(self, g, names: tuple[str, str], a: dict | None, progress: float | None):
        self._clear()
        self.graph.set_data(a["evals"] if a else None, a["moves"] if a else None)
        self.btn.setEnabled(bool(g.moves))
        if not a:
            self.note.setText(f"Analysing with Stockfish… {int((progress or 0) * 100)}%" if progress is not None else "Not analysed yet.")
            return
        self.note.setText(f"Opening: {a['opening']}" if a.get("opening") else "")
        st = {"r": 0}

        def cell(text, col, align=Qt.AlignCenter, name=None):
            l = label(text, name)
            l.setAlignment(align | Qt.AlignVCenter)
            self.grid.addWidget(l, st["r"], col)
            return l

        def box(text, col, h=32, size=16):
            b = QLabel(text)
            b.setAlignment(Qt.AlignCenter)
            b.setFixedHeight(h)
            b.setStyleSheet(f"background:#ffffff; color:#262421; border-radius:6px; font-size:{size}px; font-weight:600; padding:0 10px;")
            self.grid.addWidget(b, st["r"], col)

        cell("Players", 0, Qt.AlignLeft, "muted")
        for col, nm in ((1, names[0]), (3, names[1])):
            l = cell(nm, col)
            l.setStyleSheet("font-weight: 500;")
            l.setWordWrap(True)
        st["r"] += 1
        cell("Accuracy", 0, Qt.AlignLeft, "muted")
        for col, key in ((1, "white"), (3, "black")):
            acc = a[key]["accuracy"]
            box("—" if acc is None else f"{acc:.1f}", col)
        st["r"] += 1
        self._line(st["r"])
        st["r"] += 1
        for cls in self.ORDER:
            if not (a["white"]["counts"].get(cls, 0) or a["black"]["counts"].get(cls, 0) or cls in self.ALWAYS):
                continue
            cell(an.LABEL[cls], 0, Qt.AlignLeft, "muted")
            for col, key in ((1, "white"), (3, "black")):
                n = a[key]["counts"].get(cls, 0)
                l = cell(str(n), col)
                l.setStyleSheet(f"color:{BADGE_COLORS[cls] if n else self.T.s.muted}; font-size:14px; font-weight:500;")
            self.grid.addWidget(BadgeIcon(cls, 22), st["r"], 2, Qt.AlignCenter)
            st["r"] += 1
        self._line(st["r"])
        st["r"] += 1
        cell("Est. rating", 0, Qt.AlignLeft, "muted")
        for col, key in ((1, "white"), (3, "black")):
            rt = a[key].get("rating")
            box("—" if rt is None else str(rt), col, 30, 15)
        st["r"] += 1
        for ph in ("opening", "middlegame", "endgame"):
            cell(ph.capitalize(), 0, Qt.AlignLeft, "muted")
            for col, key in ((1, "white"), (3, "black")):
                v = a["phases"][ph][key]
                if v is None:
                    cell("—", col)
                else:
                    cls = "good" if v >= 80 else ("inaccuracy" if v >= 60 else "mistake")
                    self.grid.addWidget(BadgeIcon(cls, 22), st["r"], col, Qt.AlignCenter)
            st["r"] += 1
        for c, sw in enumerate((3, 2, 1, 2)):
            self.grid.setColumnStretch(c, sw)


class MovesTab(QWidget):
    plyClicked = Signal(int)

    def __init__(self, theme):
        super().__init__()
        self.T = theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        top = QWidget()
        t = QVBoxLayout(top)
        t.setContentsMargins(2, 0, 2, 0)
        t.setSpacing(5)
        self.ev1, self.b1, self.line1 = QLabel(""), BadgeIcon("best", 20), QLabel("")
        self.ev2, self.b2, self.line2 = QLabel(""), BadgeIcon("best", 20), QLabel("")
        for ev, b, ln in ((self.ev1, self.b1, self.line1), (self.ev2, self.b2, self.line2)):
            row = QHBoxLayout()
            ev.setAlignment(Qt.AlignCenter)
            ev.setFixedWidth(56)
            ln.setWordWrap(True)
            ln.setTextFormat(Qt.RichText)
            row.addWidget(ev)
            row.addWidget(b)
            row.addWidget(ln, 1)
            t.addLayout(row)
        self.line3 = label("", "muted", True)
        t.addWidget(self.line3)
        v.addWidget(top)
        self.list = MoveList(theme)
        self.list.plyClicked.connect(self.plyClicked)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.list)
        v.addWidget(self.scroll, 1)
        self.sans: list[str] = []
        self.boards: list[chess.Board] = []
        self.per = None
        self.evs = None

    def set_game(self, g, sans, boards, per, evs):
        self.sans, self.boards, self.per, self.evs = sans, boards, per, evs
        self.list.set_data(sans, per, chess.Board(g.start_fen).turn == chess.WHITE)
        self.set_ply(0)

    def set_ply(self, i):
        self.list.set_ply(i)
        self.scroll.ensureVisible(0, self.list.current_y() + 15, 0, 40)
        light = "background:#ffffff; color:#262421; border-radius:5px; font-size:13px; font-weight:600; padding:2px 4px;"
        dark = "background:#403d39; color:#ffffff; border-radius:5px; font-size:13px; font-weight:600; padding:2px 4px;"
        for w in (self.ev1, self.ev2):
            w.setText("")
            w.setStyleSheet("")
        self.line1.setText("")
        self.line2.setText("")
        self.b1.hide()
        self.b2.hide()
        if i == 0 or not self.per or not self.evs:
            self.line1.setText("Start of the game" if i == 0 else "")
            self.line3.setText("")
            return
        m = self.per[i - 1]
        cls, san = m["cls"], self.sans[i - 1]
        art = "an" if cls[0] in "aeiou" else "a"
        self.b1.cls = cls
        self.b1.show()
        self.b1.update()
        self.ev1.setText(fmt_eval(self.evs[i]))
        self.ev1.setStyleSheet(light if self.evs[i] >= 0 else dark)
        self.line1.setText(f"<b style='color:{TEXT_COLORS.get(cls, self.T.s.text)}'>{san}</b> is {art} {an.LABEL[cls].lower()}")
        if cls in ("inaccuracy", "mistake", "miss", "blunder") and m.get("best"):
            try:
                bsan = self.boards[i - 1].san(chess.Move.from_uci(m["best"]))
            except ValueError:
                bsan = m["best"]
            self.b2.cls = "best"
            self.b2.show()
            self.b2.update()
            self.ev2.setText(fmt_eval(self.evs[i - 1]))
            self.ev2.setStyleSheet(light if self.evs[i - 1] >= 0 else dark)
            self.line2.setText(f"<b style='color:#96bc4b'>{bsan}</b> is best")
        self.line3.setText(an.book_name(self.boards[i]) or "")
