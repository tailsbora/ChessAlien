"""History tab: recorded games + chess.com-style review, and the piece / board options added to the Customization tab."""
from __future__ import annotations

import time

import chess
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPainterPath, QShortcut
from PySide6.QtWidgets import (
    QHBoxLayout, QInputDialog, QLabel, QProgressBar, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from ..history.controller import HistoryController
from . import icons
from .review_widgets import BOARD_THEMES, MovesTab, ReviewBoard, SummaryTab, label
from .widgets import Card, IconButton, Segmented, Toggle


# ================================================================================================ extra icons (registered, icons.py untouched)
def _history_icon(p, c):
    p.setPen(icons._pen(c))
    icons._nofill(p)
    path = QPainterPath(QPointF(4.6, 8.2))
    path.arcTo(QRectF(3.0, 3.0, 18.0, 18.0), 150, -290)  # three-quarters of a circle, opened on the left
    p.drawPath(path)
    p.drawLine(QPointF(12, 7.6), QPointF(12, 12))
    p.drawLine(QPointF(12, 12), QPointF(15.2, 13.8))
    p.drawLine(QPointF(4.6, 4.4), QPointF(4.6, 8.4))
    p.drawLine(QPointF(4.6, 8.4), QPointF(8.6, 8.4))


def _first(p, c):
    p.setPen(icons._pen(c, 2.0))
    p.drawLine(QPointF(6.5, 6.5), QPointF(6.5, 17.5))
    path = QPainterPath(QPointF(17, 6))
    path.lineTo(10, 12)
    path.lineTo(17, 18)
    p.drawPath(path)


def _last(p, c):
    p.setPen(icons._pen(c, 2.0))
    p.drawLine(QPointF(17.5, 6.5), QPointF(17.5, 17.5))
    path = QPainterPath(QPointF(7, 6))
    path.lineTo(14, 12)
    path.lineTo(7, 18)
    p.drawPath(path)


def _playpause(p, c):
    icons._fill(p, c)
    path = QPainterPath(QPointF(8, 5.5))
    path.lineTo(18.5, 12)
    path.lineTo(8, 18.5)
    path.closeSubpath()
    p.drawPath(path)


def _flipboard(p, c):
    p.setPen(icons._pen(c, 1.9))
    icons._nofill(p)
    p.drawLine(QPointF(8, 19), QPointF(8, 6))
    p.drawLine(QPointF(8, 6), QPointF(5, 9))
    p.drawLine(QPointF(8, 6), QPointF(11, 9))
    p.drawLine(QPointF(16, 5), QPointF(16, 18))
    p.drawLine(QPointF(16, 18), QPointF(13, 15))
    p.drawLine(QPointF(16, 18), QPointF(19, 15))


def _trash(p, c):
    p.setPen(icons._pen(c, 1.8))
    icons._nofill(p)
    p.drawLine(QPointF(5, 7), QPointF(19, 7))
    p.drawLine(QPointF(9.5, 7), QPointF(9.5, 4.6))
    p.drawLine(QPointF(9.5, 4.6), QPointF(14.5, 4.6))
    p.drawLine(QPointF(14.5, 4.6), QPointF(14.5, 7))
    p.drawRoundedRect(QRectF(6.6, 7, 10.8, 12.6), 2, 2)
    p.drawLine(QPointF(10.2, 10.4), QPointF(10.2, 16.4))
    p.drawLine(QPointF(13.8, 10.4), QPointF(13.8, 16.4))


icons.DRAW.update({"history": _history_icon, "first": _first, "last": _last, "playpause": _playpause, "flipboard": _flipboard, "trash": _trash})


# ================================================================================================ helpers
def result_for(g) -> tuple[str, str]:
    """(text, kind) from the user's point of view; kind in win / loss / draw / none."""
    r = g.result
    if r == "1/2-1/2":
        return "Draw", "draw"
    if r in ("1-0", "0-1") and g.my_color is not None:
        won = (r == "1-0") == bool(g.my_color)
        return ("Win" if won else "Loss"), ("win" if won else "loss")
    if r in ("1-0", "0-1"):
        return r, "none"
    return "Unfinished", "none"


KIND_COLOR = {"win": "#81b64c", "loss": "#ca3431", "draw": "#a09d98", "none": "#7f8a84"}


# ================================================================================================ list of games
class GameRow(Card):
    clicked = Signal(str)
    deleteRequested = Signal(str)

    def __init__(self, ctl: HistoryController, theme, g):
        super().__init__(name="card")
        self.ctl, self.T, self.gid = ctl, theme, g.id
        self.setCursor(Qt.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 12, 12, 12)
        h.setSpacing(14)
        text, kind = result_for(g)
        dot = QLabel(text)
        dot.setAlignment(Qt.AlignCenter)
        dot.setFixedSize(84, 30)
        dot.setStyleSheet(f"background:{KIND_COLOR[kind]}; color:#ffffff; border-radius:9px; font-weight:500; font-size:13px;")
        h.addWidget(dot)
        col = QVBoxLayout()
        col.setSpacing(2)
        side = "White" if g.my_color is not False else "Black"
        if g.my_color is None:
            side = "White"
        opp = g.opponent or "Opponent"
        title = QLabel(f"You ({side}) vs {opp}")
        title.setObjectName("h2")
        col.addWidget(title)
        a = g.analysis
        when = time.strftime("%b %d, %Y  %H:%M", time.localtime(g.started))
        n = (len(g.moves) + 1) // 2
        sub = f"{when}   ·   {n} moves"
        if a and a.get("opening"):
            sub += f"   ·   {a['opening']}"
        s = QLabel(sub)
        s.setObjectName("muted")
        col.addWidget(s)
        h.addLayout(col, 1)
        self.right = QLabel("")
        self.right.setObjectName("muted")
        self.right.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(self.right)
        self.refresh(g)
        d = IconButton(theme, "trash", "Delete this game", size=36, icon_size=18, danger=True)
        d.clicked.connect(lambda: self.deleteRequested.emit(self.gid))
        h.addWidget(d)

    def refresh(self, g):
        a = g.analysis
        you = g.my_color is not False
        if a:
            y = a["white" if you else "black"]["accuracy"]
            self.right.setText(f"Accuracy  <b>{y:.1f}</b>" if y is not None else "")
            self.right.setTextFormat(Qt.RichText)
        else:
            frac = self.ctl.progress_of.get(g.id)
            self.right.setText(f"Analysing… {int(frac * 100)}%" if frac is not None else "Not analysed")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.gid)


class ListView(QWidget):
    openGame = Signal(str)

    def __init__(self, ctl: HistoryController, theme):
        super().__init__()
        self.ctl, self.T = ctl, theme
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        v.addWidget(self.scroll)
        self.inner = QWidget()
        self.inner.setMaximumWidth(1260)
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.scroll.setWidget(self.inner)
        self.lay = QVBoxLayout(self.inner)
        self.lay.setContentsMargins(28, 22, 28, 22)
        self.lay.setSpacing(12)
        self.rows: dict[str, GameRow] = {}
        ctl.gamesChanged.connect(self.rebuild)
        ctl.analysed.connect(lambda gid, err: self._refresh(gid))
        ctl.progress.connect(lambda gid, f: self._refresh(gid))
        self.rebuild()

    def _refresh(self, gid):
        r, g = self.rows.get(gid), self.ctl.get(gid)
        if r is not None and g is not None:
            r.refresh(g)
            if g.analysis is not None and not r.property("done"):
                r.setProperty("done", True)
                self.rebuild()

    def rebuild(self):
        while self.lay.count():
            it = self.lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.rows = {}
        head = QHBoxLayout()
        head.addWidget(label("History", "h1"), 1)
        ex = QPushButton("Export…")
        ex.setToolTip("Save all games as PGN, JSON (with analysis) or CSV. Games are also kept automatically in the folder shown in the dialog.")
        ex.clicked.connect(self._export)
        ex.setEnabled(bool(self.ctl.games))
        head.addWidget(ex)
        self.lay.addLayout(head)
        self.lay.addWidget(label("Every game Chess Alien watches is saved here and reviewed by Stockfish. Click a game to step through it.", "muted", True))
        if not self.ctl.games:
            c = Card()
            cv = QVBoxLayout(c)
            cv.setContentsMargins(22, 30, 22, 30)
            t = label("No games yet", "h2")
            t.setAlignment(Qt.AlignCenter)
            cv.addWidget(t)
            m = label("Play a game with Chess Alien scanning your screen. When it ends (or the board disappears) it shows up here.", "muted", True)
            m.setAlignment(Qt.AlignCenter)
            cv.addWidget(m)
            self.lay.addWidget(c)
        for g in self.ctl.games:
            r = GameRow(self.ctl, self.T, g)
            r.clicked.connect(self.openGame)
            r.deleteRequested.connect(self._delete)
            self.rows[g.id] = r
            self.lay.addWidget(r)
        self.lay.addStretch()

    def _export(self):
        from PySide6.QtWidgets import QMenu

        m = QMenu(self)
        for ext, text in (("pgn", "PGN (chess programs, lichess, chess.com)"), ("json", "JSON (everything incl. analysis)"), ("csv", "CSV (spreadsheet summary)")):
            m.addAction(text, lambda e=ext: self._export_as(e))
        m.exec(self.sender().mapToGlobal(self.sender().rect().bottomLeft()) if self.sender() else self.cursor().pos())

    def _export_as(self, ext: str):
        import os

        from PySide6.QtWidgets import QFileDialog, QMessageBox

        from ..history.export import export_games

        start = os.path.join(os.path.expanduser("~"), "Documents", f"chess_alien_games.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Export games", start, f"*.{ext}")
        if not path:
            return
        if not path.lower().endswith("." + ext):
            path += "." + ext
        try:
            n = export_games(self.ctl.games, path)
            QMessageBox.information(self, "Export", f"Exported {n} games.")
        except OSError as e:
            QMessageBox.warning(self, "Export failed", str(e))

    def _delete(self, gid):
        from PySide6.QtWidgets import QMessageBox

        if QMessageBox.question(self, "Delete game", "Delete this game from the history? This cannot be undone.") == QMessageBox.Yes:
            self.ctl.delete(gid)


# ================================================================================================ review
class ReviewView(QWidget):
    back = Signal()

    def __init__(self, ctl: HistoryController, theme):
        super().__init__()
        self.ctl, self.T = ctl, theme
        self.g = None
        self.ply = 0
        self.boards: list[chess.Board] = []
        self.moves: list[chess.Move] = []
        self.sans: list[str] = []
        self.you_color = True
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 12, 20, 14)
        v.setSpacing(8)
        top = QHBoxLayout()
        self.btn_back = QPushButton("‹  History")
        self.btn_back.setObjectName("ghost")
        self.btn_back.clicked.connect(self.back)
        top.addWidget(self.btn_back)
        self.title = label("", "muted")
        top.addWidget(self.title, 1)
        v.addLayout(top)
        body = QHBoxLayout()
        body.setSpacing(16)
        v.addLayout(body, 1)
        self.board = ReviewBoard(ctl, theme)
        self.board.renameRequested.connect(self._rename)
        body.addWidget(self.board, 1)

        panel = Card()
        panel.setFixedWidth(372)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(14, 12, 14, 12)
        pv.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label("Game Review", "h2"))
        head.addStretch()
        self.seg = Segmented(theme, [("review", "Review"), ("moves", "Moves")], "review")
        self.seg.setFixedWidth(190)
        self.seg.changed.connect(self._tab)
        head.addWidget(self.seg)
        pv.addLayout(head)
        self.tabs = QStackedWidget()
        self.summary = SummaryTab(theme)
        self.moves_tab = MovesTab(theme)
        self.tabs.addWidget(self.summary)
        self.tabs.addWidget(self.moves_tab)
        pv.addWidget(self.tabs, 1)
        nav = QHBoxLayout()
        nav.setSpacing(5)
        self.nav = {}
        for key, ic, tip in (("first", "first", "First move (Home)"), ("prev", "prev", "Previous move (←)"), ("play", "playpause", "Play / pause (Space)"),
                             ("next", "next", "Next move (→)"), ("last", "last", "Last move (End)")):
            b = IconButton(theme, ic, tip, size=46, icon_size=22)
            nav.addWidget(b)
            self.nav[key] = b
        nav.addSpacing(6)
        self.nav["flip"] = IconButton(theme, "flipboard", "Flip board (F)", size=46, icon_size=22)
        nav.addWidget(self.nav["flip"])
        pv.addLayout(nav)
        body.addWidget(panel)

        self.nav["first"].clicked.connect(lambda: self.goto(0))
        self.nav["prev"].clicked.connect(lambda: self.goto(self.ply - 1))
        self.nav["next"].clicked.connect(lambda: self.goto(self.ply + 1))
        self.nav["last"].clicked.connect(lambda: self.goto(10 ** 6))
        self.nav["play"].clicked.connect(self._toggle_play)
        self.nav["flip"].clicked.connect(self._flip)
        self.summary.startReview.connect(lambda: (self._show("moves"), self.goto(1)))
        self.summary.plyClicked.connect(lambda i: (self._show("moves"), self.goto(i)))
        self.moves_tab.plyClicked.connect(self.goto)
        self._timer = QTimer(self)
        self._timer.setInterval(900)
        self._timer.timeout.connect(lambda: self.goto(self.ply + 1))
        for key, fn in ((Qt.Key_Left, lambda: self.goto(self.ply - 1)), (Qt.Key_Right, lambda: self.goto(self.ply + 1)),
                        (Qt.Key_Home, lambda: self.goto(0)), (Qt.Key_End, lambda: self.goto(10 ** 6)),
                        (Qt.Key_Space, self._toggle_play), (Qt.Key_F, self._flip)):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)
        ctl.analysed.connect(self._analysed)
        ctl.progress.connect(self._progress)

    # ------------------------------------------------------------------ data
    def open(self, g):
        self.g = g
        self._timer.stop()
        self.boards = g.boards()
        self.moves = [chess.Move.from_uci(u) for u in g.moves]
        self.sans = g.san_list()
        self.you_color = True if g.my_color is None else bool(g.my_color)
        self.board.flipped = not self.you_color
        self.ply = 0
        self._refresh()
        self._show("review")
        self.goto(0)
        self.setFocus()

    def _refresh(self):
        g = self.g
        a = g.analysis
        self._labels()
        self.board.set_game(self.boards, self.moves, a["moves"] if a else None, a["evals"] if a else None)
        yc = self.you_color
        names = ("You" if yc else (g.opponent or "Opponent"), (g.opponent or "Opponent") if yc else "You")
        self.summary.set_game(g, names, a, self.ctl.progress_of.get(g.id))
        self.moves_tab.set_game(g, self.sans, self.boards, a["moves"] if a else None, a["evals"] if a else None)
        text, _ = result_for(g)
        side = "White" if yc else "Black"
        self.title.setText(f"{time.strftime('%b %d, %Y  %H:%M', time.localtime(g.started))}   ·   You played {side}   ·   {text}")

    def _labels(self):
        """Board bottom = the side facing the viewer; the opponent's name (top or bottom) is the clickable one."""
        g, a, yc = self.g, self.g.analysis, self.you_color
        you_bottom = (self.board.flipped == (not yc))
        ya = oa = ""
        if a:
            Y, O = a["white" if yc else "black"], a["black" if yc else "white"]
            ya = f"{Y['accuracy']:.1f}%" if Y["accuracy"] is not None else ""
            oa = f"{O['accuracy']:.1f}%" if O["accuracy"] is not None else ""
        you, opp = "You", (g.opponent or "Opponent")
        if you_bottom:
            self.board.bottom_name, self.board.bottom_sub, self.board.top_name, self.board.top_sub = you, ya, opp, oa
        else:
            self.board.bottom_name, self.board.bottom_sub, self.board.top_name, self.board.top_sub = opp, oa, you, ya
        self.board.top_clickable = you_bottom
        self.board.update()

    def _analysed(self, gid, err):
        if self.g is not None and self.g.id == gid:
            self._refresh()
            self.goto(self.ply)

    def _progress(self, gid, frac):
        if self.g is not None and self.g.id == gid and self.g.analysis is None:
            self.summary.note.setText(f"Analysing with Stockfish… {int(frac * 100)}%")

    # ------------------------------------------------------------------ navigation
    def goto(self, i: int):
        if self.g is None:
            return
        self.ply = max(0, min(len(self.moves), i))
        self.board.set_ply(self.ply)
        self.moves_tab.set_ply(self.ply)
        self.summary.graph.set_ply(self.ply)
        if self.ply >= len(self.moves):
            self._timer.stop()

    def _show(self, key):
        self.tabs.setCurrentIndex(0 if key == "review" else 1)
        self.seg.setCurrent(key)

    def _tab(self, key):
        self.tabs.setCurrentIndex(0 if key == "review" else 1)

    def _toggle_play(self):
        if self._timer.isActive():
            self._timer.stop()
            return
        if self.ply >= len(self.moves):
            self.goto(0)
        self._show("moves")
        self._timer.start()

    def _flip(self):
        self.board.flipped = not self.board.flipped
        self._labels()

    def _rename(self):
        if self.g is None:
            return
        txt, ok = QInputDialog.getText(self, "Opponent", "Opponent name:", text=self.g.opponent)
        if ok:
            self.ctl.rename_opponent(self.g.id, txt)
            self._refresh()


# ================================================================================================ the tab
class HistoryPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.ctl: HistoryController = win.history
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        v.addWidget(self.stack)
        self.list = ListView(self.ctl, win.T)
        self.review = ReviewView(self.ctl, win.T)
        self.stack.addWidget(self.list)
        self.stack.addWidget(self.review)
        self.list.openGame.connect(self.open_game)
        self.review.back.connect(lambda: self.stack.setCurrentIndex(0))

    def open_game(self, gid: str):
        g = self.ctl.get(gid)
        if g is None:
            return
        if g.analysis is None:
            self.ctl.queue(gid)
        self.review.open(g)
        self.stack.setCurrentIndex(1)


# ================================================================================================ customization card
class PiecePreview(QWidget):
    """The twelve pieces as the review board will draw them."""

    def __init__(self, ctl: HistoryController, theme):
        super().__init__()
        self.ctl, self.T = ctl, theme
        self.setMinimumHeight(150)
        ctl.piecesChanged.connect(self.update)
        ctl.prefsChanged.connect(self.update)

    def paintEvent(self, e):
        _, light, dark = BOARD_THEMES.get(self.ctl.prefs.get("board_theme", "green"), BOARD_THEMES["green"])
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        n = 6
        c = min(self.width() / n, self.height() / 2)
        ox = (self.width() - c * n) / 2
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(ox, 0, c * n, c * 2), 10, 10)
        p.setClipPath(clip)
        types = [chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING]
        dpr = self.devicePixelRatioF()
        for j, color in enumerate((chess.WHITE, chess.BLACK)):
            for i, t in enumerate(types):
                r = QRectF(ox + i * c, j * c, c, c)
                p.fillRect(r, QColor(light if (i + j) % 2 == 0 else dark))
                p.drawPixmap(r.topLeft(), self.ctl.pieces.pixmap(chess.Piece(t, color), int(c), dpr))


def attach_customization(custom_page, win):
    """Adds a 'Review board' card to the Customization tab (piece set, board colours, arrows, badges)."""
    ctl: HistoryController = win.history
    T = win.T
    card = Card()
    v = QVBoxLayout(card)
    v.setContentsMargins(20, 16, 20, 16)
    v.setSpacing(10)
    v.addWidget(label("Review board", "h2"))
    v.addWidget(label("How games look in the History tab. The pieces are always the chess.com ones. Chess Alien upgrades them by itself "
                      "whenever your board on screen shows them larger than what it has stored (zoom your board in once for the sharpest set).", "muted", True))
    prev = PiecePreview(ctl, T)
    status = label("", "muted")
    v.addWidget(prev)
    srow = QHBoxLayout()
    srow.addWidget(status, 1)
    recap = QPushButton("Refresh from screen")
    recap.setToolTip("Forget pieces cut from your screen and go back to the bundled chess.com set (use after changing your piece theme on the site).")
    recap.clicked.connect(lambda: ctl.recapture_pieces())
    srow.addWidget(recap)
    v.addLayout(srow)
    boards = Segmented(T, [(k, t[0]) for k, t in BOARD_THEMES.items()], ctl.prefs.get("board_theme", "green"))
    boards.changed.connect(lambda k: ctl.set_pref("board_theme", k))
    boards.setFixedWidth(420)
    v.addWidget(label("Board colours", "h2"))
    v.addWidget(boards)

    def toggle_row(title, sub, key):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 4, 0, 4)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(label(title, "h2"))
        col.addWidget(label(sub, "muted", True))
        h.addLayout(col, 1)
        t = Toggle(T, bool(ctl.prefs.get(key, True)))
        t.toggled.connect(lambda val: ctl.set_pref(key, bool(val)))
        h.addWidget(t, 0, Qt.AlignRight | Qt.AlignVCenter)
        return w

    v.addWidget(toggle_row("Move badges", "The round quality icon (Best, Mistake, Blunder…) on the last move.", "show_badges"))
    v.addWidget(toggle_row("Best-move arrow", "Green arrow showing what the engine wanted instead of a mistake.", "show_arrows"))

    def sync():
        from ..history.pieces import best_cells

        cells = best_cells()
        status.setText(f"Piece quality: {min(cells.values()) if cells else 0}px per square at best capture.")

    ctl.piecesChanged.connect(sync)
    ctl.piecesChanged.connect(lambda: custom_page.prev.update())
    sync()
    lay = custom_page.lay
    lay.insertWidget(max(0, lay.count() - 1), card)  # before the trailing stretch
