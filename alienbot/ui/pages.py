"""The five tabs: Play, Capture, Customization, Settings, About."""
from __future__ import annotations

import os

import chess
import time

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .. import theme as th
from .opening_picker import OpeningButton
from .widgets import BoardPreview, Card, ColorButton, EloSlider, LogoMark, Segmented, Slider, Toggle, ValueSlider


def label(text, name=None, wrap=False):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    return l


def row(title: str, sub: str, widget: QWidget) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 4, 0, 4)
    box = QVBoxLayout()
    box.setSpacing(1)
    box.addWidget(label(title, "h2"))
    if sub:
        box.addWidget(label(sub, "muted", True))
    lay.addLayout(box, 1)
    lay.addWidget(widget, 0, Qt.AlignRight | Qt.AlignVCenter)
    return w


def hline(theme):
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f"background:{theme.s.border};")
    theme.changed.connect(lambda: f.setStyleSheet(f"background:{theme.s.border};"))
    return f


class Page(QScrollArea):
    def __init__(self, title: str, subtitle: str):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setMaximumWidth(1260)  # on a big / full-screen window the content stays a readable column
        self.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.setWidget(inner)
        self.lay = QVBoxLayout(inner)
        self.lay.setContentsMargins(28, 22, 28, 22)
        self.lay.setSpacing(16)
        self.lay.addWidget(label(title, "h1"))
        s = label(subtitle, "muted", True)
        self.lay.addWidget(s)


def card_box(parent_layout, margins=(20, 16, 20, 16), spacing=10) -> QVBoxLayout:
    c = Card()
    parent_layout.addWidget(c)
    v = QVBoxLayout(c)
    v.setContentsMargins(*margins)
    v.setSpacing(spacing)
    return v


STATUS_TEXT = {
    "idle": ("Not scanning", "Press Start to begin watching your screen."),
    "searching": ("Looking for a board…", "Open a chess board on screen. Chess Alien finds it automatically."),
    "syncing": ("Reading the position…", "Hold on - making sure the position is correct."),
    "opponent": ("Opponent's turn", "Nothing is shown until it's your move."),
    "mymove": ("Your move", "Suggestion highlighted on the board."),
    "turn_unknown": ("Waiting for a move", "Can't tell whose turn it is yet - will lock on after the next move."),
    "no_model": ("Stockfish not found", "Install it (brew install stockfish / sudo apt install stockfish) or set STOCKFISH_PATH, then restart Chess Alien."),
    "need_opponent": ("New game", "Tell Chess Alien your opponent's rating to begin."),
    "gameover": ("Game over", "Start a new game to continue."),
}


class StatusDot(QWidget):
    COLORS = {"mymove": "#47c872", "opponent": "#7f9a8a", "idle": "#55605a", "searching": "#e8b339", "syncing": "#e8b339",
              "need_opponent": "#e8b339", "turn_unknown": "#e8b339", "no_model": "#e5484d", "gameover": "#e5484d"}

    def __init__(self):
        super().__init__()
        self.setFixedSize(16, 16)
        self.key = "idle"

    def set_key(self, k):
        self.key = k
        self.update()

    def paintEvent(self, e):
        from PySide6.QtGui import QPainter

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self.COLORS.get(self.key, "#55605a"))
        glow = QColor(c)
        glow.setAlpha(60)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(self.rect())
        p.setBrush(c)
        p.drawEllipse(self.rect().adjusted(4, 4, -4, -4))


class PlayPage(Page):
    startToggled = Signal(bool)
    eloChanged = Signal(int)

    def __init__(self, win):
        super().__init__("Chess Alien", "Reads the board on your screen and shows your best move when it's your turn.")
        self.win = win
        T, S = win.T, win.S
        body = QHBoxLayout()
        body.setSpacing(18)
        self.lay.addLayout(body, 1)

        left = Card()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(14, 14, 14, 14)
        self.preview = BoardPreview(T, S)
        ll.addWidget(self.preview)
        body.addWidget(left, 5)

        right = QVBoxLayout()
        right.setSpacing(14)
        body.addLayout(right, 4)

        sc = card_box(right, spacing=8)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.dot = StatusDot()
        self.status = label("Not scanning", "h1")
        self.status.setStyleSheet("font-size: 24px; font-weight: 500;")
        head.addWidget(self.dot)
        head.addWidget(self.status, 1)
        sc.addLayout(head)
        self.sub = label(STATUS_TEXT["idle"][1], "muted", True)
        sc.addWidget(self.sub)
        self.moveCard = QFrame()
        self.moveCard.setObjectName("card2")
        mv = QHBoxLayout(self.moveCard)
        mv.setContentsMargins(16, 12, 16, 12)
        self.move_big = QLabel("")
        self.move_big.setStyleSheet("font-size: 32px; font-weight: 500;")
        self.move_meta = QLabel("")
        self.move_meta.setObjectName("muted")
        self.move_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        mv.addWidget(self.move_big)
        mv.addStretch()
        mv.addWidget(self.move_meta)
        sc.addWidget(self.moveCard)
        self.moveCard.hide()
        self.btn = QPushButton("Start scanning")
        self.btn.setObjectName("primary")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.clicked.connect(self._toggle)
        sc.addWidget(self.btn)

        ac = card_box(right, spacing=6)
        self.ap = Toggle(T, S.autoplay)
        self.ap.toggled.connect(win.set_autoplay)
        ac.addWidget(row("Auto-play", "Clicks the start square, then the end square. Esc stops it.", self.ap))
        ac.addWidget(hline(T))
        self.ap_ov = Toggle(T, S.autoplay_overlay)
        self.ap_ov.toggled.connect(win.set_autoplay_overlay)
        ac.addWidget(row("Show move colours too", "", self.ap_ov))
        ec = card_box(right)
        ec.addWidget(label("Elo", "h2"))
        self.elo = EloSlider(T, S.elo)
        self.elo.valueChanged.connect(self.eloChanged)
        ec.addWidget(self.elo)
        ec.addWidget(label("Your opponent's rating. Higher = deeper search and purer best moves.", "muted", True))
        oc = card_box(right)
        oc.addWidget(label("Opening", "h2"))
        self.opening = OpeningButton(T, lambda: win.my_color, S.opening, height=38)
        self.opening.chosen.connect(win.set_opening)
        oc.addWidget(self.opening)
        oc.addWidget(label("Auto lets the engine decide. Pick an opening and Chess Alien plays its book moves for as long as your opponent stays in the line.", "muted", True))
        right.addStretch()
        self.scanning = False
        self._sync_since = None
        self._hint = QTimer(self)
        self._hint.setInterval(1500)
        self._hint.timeout.connect(self._check_hint)
        self._hint.start()

    def _check_hint(self):
        if self._sync_since and time.time() - self._sync_since > 9:
            self.sub.setText("Can't read the pieces on this theme yet. Start a new game from the starting position and Chess Alien will learn them, or move the board fully into view.")

    def _toggle(self):
        self.set_scanning(not self.scanning)
        self.startToggled.emit(self.scanning)

    def set_scanning(self, on: bool):
        self.scanning = on
        self.btn.setText("Stop scanning" if on else "Start scanning")
        self.btn.setObjectName("danger" if on else "primary")
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)
        if not on:
            self.set_state({"status": "idle", "board": None, "sugg": None})

    def set_state(self, st: dict):
        key = st.get("status", "idle")
        if key == "syncing":
            self._sync_since = self._sync_since or time.time()
        else:
            self._sync_since = None
        title, sub = STATUS_TEXT.get(key, STATUS_TEXT["idle"])
        self.status.setText(title)
        self.sub.setText(sub)
        self.dot.set_key(key)
        sg = st.get("sugg")
        board = chess.Board(st["fen"]) if st.get("fen") else None
        if sg and board:
            san = board.san(chess.Move.from_uci(sg[3]))
            self.move_big.setText(san)
            ev = sg[4] if len(sg) > 4 and sg[4] else ""
            self.move_meta.setText(f"{sg[2]:.0f}% accuracy" + (f"   ·   Eval {ev}" if ev else ""))
            self.moveCard.show()
        else:
            self.moveCard.hide()
        self.preview.set_state(board, st.get("flipped", False), (sg[0], sg[1], sg[2]) if sg else None)


class CapturePage(Page):
    detectClicked = Signal()
    pickClicked = Signal()
    resetClicked = Signal()
    resetPiecesClicked = Signal()

    def __init__(self, win):
        super().__init__("Capture", "Where Chess Alien looks for the board. Auto-detect works for most sites and themes.")
        T, S = win.T, win.S
        self.S = S
        self._detected = None
        top = QHBoxLayout()
        top.setSpacing(18)
        self.lay.addLayout(top)

        c = Card()
        v = QVBoxLayout(c)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(10)
        v.addWidget(label("Board region", "h2"))
        self.info = label("", "muted", True)
        v.addWidget(self.info)
        b1 = QHBoxLayout()
        auto = QPushButton("Auto-detect")
        auto.setObjectName("primary")
        auto.clicked.connect(self.detectClicked)
        pick = QPushButton("Select region…")
        pick.clicked.connect(self.pickClicked)
        rst = QPushButton("Clear")
        rst.clicked.connect(self.resetClicked)
        for b in (auto, pick, rst):
            b.setCursor(Qt.PointingHandCursor)
            b1.addWidget(b)
        v.addLayout(b1)
        v.addWidget(hline(T))
        self.colour = Segmented(T, [("auto", "Auto"), ("white", "White"), ("black", "Black")], S.user_color)
        self.colour.setFixedWidth(230)
        self.colour.changed.connect(lambda k: (setattr(S, "user_color", k), S.save(), self._refresh_orient()))
        v.addWidget(row("Your colour", "Auto uses what the app recognises. If it gets it wrong, pick your colour here.", self.colour))
        v.addWidget(hline(T))
        self.mon = Segmented(T, [("1", "Display 1")], str(S.monitor))
        self.mon.changed.connect(lambda k: setattr(S, "monitor", int(k)))
        v.addWidget(row("Monitor", "Which screen the board is on.", self.mon))
        self.iv = ValueSlider(T, 50, 1000, S.interval_ms, step=10, suffix=" ms", slider_width=150)
        self.iv.valueChanged.connect(lambda v_: setattr(S, "interval_ms", int(v_)))
        w = self.iv
        v.addWidget(row("Scan interval", "Lower is snappier, higher uses less CPU.", w))
        top.addWidget(c, 5)

        pc = Card()
        pv = QVBoxLayout(pc)
        pv.setContentsMargins(20, 16, 20, 16)
        pv.addWidget(label("Live view", "h2"))
        self.img = QLabel()
        self.img.setFixedSize(300, 300)
        self.img.setAlignment(Qt.AlignCenter)
        self.img.setStyleSheet("border-radius: 12px;")
        pv.addWidget(self.img, 0, Qt.AlignHCenter)
        self.orient = label("", "muted")
        self.orient.setAlignment(Qt.AlignHCenter)
        pv.addWidget(self.orient)
        top.addWidget(pc, 4)

        pcard = card_box(self.lay)
        pcard.addWidget(label("Piece recognition", "h2"))
        pcard.addWidget(label("Pieces are matched against shapes learned from your board theme. They improve automatically while you play a game from the starting position. If your theme confuses the bot, reset and start a new game.", "muted", True))
        rb = QPushButton("Reset learned pieces")
        rb.clicked.connect(self.resetPiecesClicked)
        rb.setCursor(Qt.PointingHandCursor)
        pcard.addWidget(rb, 0, Qt.AlignLeft)
        self.lay.addStretch()
        self.set_region(S.region)

    def set_monitors(self, n: int, current: int):
        n = max(1, n)
        self.mon.set_options([(str(i + 1), f"Display {i + 1}") for i in range(n)], str(min(max(1, current), n)))
        self.mon.setFixedWidth(min(130 * n, 390))

    def set_region(self, region):
        if region and len(region) == 3:
            self.info.setText(f"Locked on a {region[2]}×{region[2]} px board at ({region[0]}, {region[1]}).")
        else:
            self.info.setText("No board locked yet. Start scanning or press Auto-detect.")

    def set_frame(self, qimg):
        self.img.setPixmap(QPixmap.fromImage(qimg).scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def set_orientation(self, flipped: bool, my_color):
        self._detected = flipped
        self._refresh_orient()

    def _refresh_orient(self):
        manual = self.S.user_color in ("white", "black")
        if self._detected is None and not manual:
            self.orient.setText("")
            return
        side = self.S.user_color.capitalize() if manual else ("Black" if self._detected else "White")
        mode = "set by you" if manual else "detected"
        self.orient.setText(f"You are playing {side} ({mode}, bottom of the board).")


class CustomizePage(Page):
    def __init__(self, win):
        super().__init__("Customization", "Make Chess Alien yours: colour scheme and how the suggestion is drawn.")
        self.win = win
        T, S = win.T, win.S

        sc = card_box(self.lay)
        sc.addWidget(label("Colour scheme", "h2"))
        grid = QGridLayout()
        grid.setSpacing(12)
        self.chips = {}
        for i, key in enumerate(th.ORDER):
            chip = SchemeChip(T, th.SCHEMES[key])
            chip.clicked.connect(lambda _=False, k=key: win.set_scheme(k))
            self.chips[key] = chip
            grid.addWidget(chip, i // 3, i % 3)
        sc.addLayout(grid)

        oc = card_box(self.lay)
        oc.addWidget(label("Suggestion highlight", "h2"))
        self.prev = BoardPreview(T, S)
        self.prev.setMinimumSize(220, 220)
        b = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
        self.b = b
        self.prev.set_state(b, False, (chess.D1, chess.G4, 100.0))
        body = QHBoxLayout()
        body.setSpacing(24)
        body.addWidget(self.prev, 3)
        opts = QVBoxLayout()
        opts.setSpacing(6)
        self.c_from = ColorButton(T, S.from_color)
        self.c_path = ColorButton(T, S.path_color)
        self.c_dest = ColorButton(T, S.dest_color)
        self.c_from.colorChanged.connect(lambda c: self._set("from_color", c))
        self.c_path.colorChanged.connect(lambda c: self._set("path_color", c))
        self.c_dest.colorChanged.connect(lambda c: self._set("dest_color", c))
        opts.addWidget(row("Piece square", "The piece to move.", self.c_from))
        opts.addWidget(row("Path squares", "Squares it travels over.", self.c_path))
        opts.addWidget(row("Target square", "Where it lands.", self.c_dest))
        self.alpha = ValueSlider(T, 10, 100, int(round(S.overlay_alpha * 100)), suffix="%", slider_width=120)
        self.alpha.valueChanged.connect(lambda v: self._set("overlay_alpha", v / 100.0))
        opts.addWidget(row("Opacity", "50% by default.", self.alpha))
        self.t_path = Toggle(T, S.show_path)
        self.t_path.toggled.connect(lambda v: self._set("show_path", v))
        self.t_pct = Toggle(T, S.show_percent)
        self.t_pct.toggled.connect(lambda v: self._set("show_percent", v))
        opts.addWidget(row("Show path", "", self.t_path))
        opts.addWidget(row("Show percentage", "How close to the best move.", self.t_pct))
        body.addLayout(opts, 4)
        oc.addLayout(body)
        self.lay.addStretch()

    def _set(self, k, v):
        setattr(self.win.S, k, v)
        self.win.S.save()
        self.prev.update()
        self.win.overlay_refresh()


class SchemeChip(QPushButton):
    def __init__(self, theme, scheme):
        super().__init__()
        self.T, self.sc = theme, scheme
        self.setFixedHeight(64)
        self.setCursor(Qt.PointingHandCursor)
        theme.changed.connect(self.update)

    def paintEvent(self, e):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QFont, QPainter, QPen

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sc, cur = self.sc, self.T.s
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        active = cur.key == sc.key
        p.setPen(QPen(QColor(cur.accent if active else cur.border), 3 if active else 1.5))
        p.setBrush(QColor(sc.card))
        p.drawRoundedRect(r, 14, 14)
        p.setPen(Qt.NoPen)
        for i, c in enumerate((sc.bg, sc.card2, sc.accent, sc.accent_hi)):
            p.setBrush(QColor(c))
            p.drawRoundedRect(QRectF(r.left() + 12 + i * 22, r.top() + 12, 18, 18), 6, 6)
        f = QFont("Lexend", 10)
        p.setFont(f)
        p.setPen(QColor(sc.text))
        p.drawText(QRectF(r.left() + 12, r.top() + 34, r.width() - 24, 22), Qt.AlignLeft | Qt.AlignVCenter, sc.name)


class SettingsPage(Page):
    reloadModel = Signal()

    def __init__(self, win):
        super().__init__("Settings", "How Chess Alien behaves.")
        self.win = win
        T, S = win.T, win.S
        c = card_box(self.lay)
        t1 = Toggle(T, S.minimize_to_corner)
        t1.toggled.connect(lambda v: (setattr(S, "minimize_to_corner", v), S.save()))
        c.addWidget(row("Minimise to the top-right corner", "Collapses into a tiny bar with only rating, colour and close.", t1))
        c.addWidget(hline(T))
        t2 = Toggle(T, S.start_collapsed)
        t2.toggled.connect(lambda v: (setattr(S, "start_collapsed", v), S.save()))
        c.addWidget(row("Start minimised", "Open straight into the corner bar.", t2))
        c.addWidget(hline(T))
        from ..config import set_launch_at_startup, startup_enabled

        t3 = Toggle(T, startup_enabled())
        t3.toggled.connect(lambda v: set_launch_at_startup(v))
        c.addWidget(row("Launch when I log in", "Chess Alien opens by itself and starts scanning.", t3))
        c.addWidget(hline(T))
        dmin = ValueSlider(T, 0, 500, int(S.delay_min_s), suffix=" s", slider_width=150)
        dmax = ValueSlider(T, 0, 500, int(S.delay_max_s), suffix=" s", slider_width=150)

        def set_delay(which, v):
            v = int(v)
            if which == "min":
                S.delay_min_s = v
                if v > S.delay_max_s:
                    S.delay_max_s = v
                    dmax.setValue(v)
            else:
                S.delay_max_s = v
                if v < S.delay_min_s:
                    S.delay_min_s = v
                    dmin.setValue(v)
            S.save()

        dmin.valueChanged.connect(lambda v: set_delay("min", v))
        dmax.valueChanged.connect(lambda v: set_delay("max", v))
        c.addWidget(row("Random delay - minimum", "Before a suggestion appears, wait a random time between the minimum and maximum. 0 = instant.", dmin))
        c.addWidget(row("Random delay - maximum", "Up to 500 s. Leave both at 0 to show moves immediately.", dmax))
        c.addWidget(hline(T))
        hc = Toggle(T, S.hide_from_capture)
        hc.toggled.connect(lambda v: win.set_capture_hidden(v))
        c.addWidget(row("Hide from screenshots and screen sharing", "On: Chess Alien's windows and the move highlight never show up in screenshots, recordings or screen shares. Off: they are captured like any other window.", hc))
        c.addWidget(hline(T))
        ao = Toggle(T, S.ask_opponent)
        ao.toggled.connect(lambda v: (setattr(S, "ask_opponent", v), S.save()))
        c.addWidget(row("Ask opponent's rating each game", "Pops up when a new game starts.", ao))
        c.addWidget(hline(T))
        hz = ValueSlider(T, 0, 200, int(round(S.humanize * 100)), suffix="%", slider_width=150)
        hz.valueChanged.connect(lambda v: (setattr(S, "humanize", v / 100.0), S.save()))
        c.addWidget(row("Aggression", "How hard it goes for attacks and trades against weaker opponents (100% = default).", hz))
        c.addWidget(hline(T))
        sp = ValueSlider(T, 0.25, 4.0, float(S.autoplay_speed), step=0.05, suffix="x", decimals=2, slider_width=150)
        sp.valueChanged.connect(lambda v: (setattr(S, "autoplay_speed", float(v)), S.save()))
        c.addWidget(row("Auto-play speed", "How fast the pointer glides when Auto-play moves a piece (1x = normal).", sp))
        self.lay.addStretch()

    def set_model_info(self, text: str):
        pass


class AboutPage(Page):
    def __init__(self, win):
        super().__init__("About Chess Alien", "A chess assistant that reads your screen and plays Stockfish-grade moves.")
        T = win.T
        hero = card_box(self.lay, margins=(24, 22, 24, 22), spacing=18)
        top = QHBoxLayout()
        top.setSpacing(22)
        self.mark = LogoMark(T, size=112, width=2.4, breathe=True, flow=True)
        top.addWidget(self.mark, 0, Qt.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(4)
        nm = label("CHESS ALIEN", "h1")
        nm.setStyleSheet("font-size: 30px; font-weight: 500; letter-spacing: 4px;")
        col.addWidget(nm)
        col.addWidget(label("Stockfish-powered chess assistant for Windows, macOS and Linux", "muted"))
        col.addSpacing(6)
        col.addWidget(label("\u00a9 2026 tailsbora. Free software under the GNU GPL v3.", "h2"))
        from .. import __version__

        col.addWidget(label(f"Version {__version__}", "muted"))
        top.addLayout(col, 1)
        hero.addLayout(top)

        c = card_box(self.lay)
        c.addWidget(label("How it works", "h2"))
        c.addWidget(label("1. Finds the board on your screen and reads every square.\n2. Follows the game move by move, so it knows exactly whose turn it is.\n3. Asks Stockfish for the best move, shaped by your opponent's rating.\n4. Highlights the piece, its path and how accurate the move is - or plays it for you when Auto-play is on.", "muted", True))
        f = card_box(self.lay)
        f.addWidget(label("Fair play", "h2"))
        f.addWidget(label("Use it for practice, analysis, bot games and training. Using a move assistant in rated games against real people on chess.com, lichess or elsewhere breaks their rules and can get your account closed.", "muted", True))
        self.lay.addStretch()
