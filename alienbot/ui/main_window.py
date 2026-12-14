"""Main window: rounded frameless shell, sidebar tabs, minimise-to-corner animation, orchestration."""
from __future__ import annotations

import os

import chess
from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QSizeGrip, QSystemTrayIcon, QVBoxLayout, QWidget

from .. import theme as th
from ..capture.board_detect import find_board
from ..config import TEMPLATES_PATH, Settings
from ..service import CaptureWorker
from . import icons
from .compact import PILL_H, PILL_W, CompactPill
from .overlay import Overlay, physical_to_logical
from ..history.controller import HistoryController
from .history_page import HistoryPage, attach_customization
from .pages import AboutPage, CapturePage, CustomizePage, PlayPage, SettingsPage
from .widgets import FadeStack, IconButton, LogoMark, logo_colors

TABS = [("play", "play", "Play"), ("capture", "capture", "Capture"), ("history", "history", "History"), ("custom", "brush", "Customization"), ("settings", "gear", "Settings"), ("about", "info", "About")]


class Ghost(QWidget):
    """Snapshot of the window that flies to / from the corner."""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.pm: QPixmap | None = None
        self.radius = 20

    def paintEvent(self, e):
        if not self.pm:
            return
        from PySide6.QtGui import QPainterPath

        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
        p.setClipPath(path)
        p.drawPixmap(self.rect(), self.pm)


class TabButton(QWidget):
    def __init__(self, theme, icon, text, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.btn = IconButton(theme, icon, text, size=50, icon_size=26, tab=True)
        lay.addWidget(self.btn, 0, Qt.AlignHCenter)
        self.lbl = QLabel(text)
        self.lbl.setAlignment(Qt.AlignHCenter)
        self.lbl.setObjectName("muted")
        self.lbl.setStyleSheet("font-size: 10px; font-weight: 500;")
        lay.addWidget(self.lbl)
        self.setFixedWidth(84)


class MainWindow(QWidget):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.S = Settings.load()
        from . import capture_guard

        capture_guard.ENABLED = bool(self.S.hide_from_capture)
        self.T = th.ThemeManager(self.S.scheme)
        self.setWindowTitle("Chess Alien")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(1060, 720)
        self.setMinimumSize(900, 640)
        self.setWindowIcon(icons.logo_icon("#9bf5b6", "#1d7a3e"))

        self.my_color: bool | None = None  # colour the user plays (None until a board is read)
        self.overlay = Overlay(self.S)
        self._snap = ({}, None)
        self.pill = CompactPill(self.T, self.S)
        self.ghost = Ghost()
        self._saved_geo: QRect | None = None
        self._saved_pm: QPixmap | None = None
        self._anim: QParallelAnimationGroup | None = None
        self._frame = (None, None)

        self.history = HistoryController(self)  # records + analyses games; listens only, never feeds the worker
        self._build()
        self.T.changed.connect(self._restyle)
        self._restyle()

        self.worker = CaptureWorker(self.S, lambda: self._snap)
        self.worker.stateChanged.connect(self.on_state)
        self.worker.regionFound.connect(self.on_region)
        self.worker.framePreview.connect(self.capture.set_frame)
        self.worker.start()

        self.pill.eloChanged.connect(self.set_elo)
        self.pill.autoplayChanged.connect(self.set_autoplay)
        self.worker.autoplayOff.connect(lambda: self.set_autoplay(False))
        self.pill.openingChanged.connect(self.set_opening)
        self.pill.schemeCycle.connect(self.T.cycle)
        self.pill.expandRequested.connect(self.expand)
        self.pill.hideRequested.connect(self.hide_app)
        self.pill.closeRequested.connect(self.quit)
        self._model_info()
        QTimer.singleShot(600, self._autostart)
        self._tray()
        if self.S.start_collapsed:
            QTimer.singleShot(900, self.collapse)

    def _tray(self):
        from PySide6.QtGui import QAction
        from PySide6.QtWidgets import QMenu

        self.tray = QSystemTrayIcon(icons.logo_icon(*logo_colors(self.T)), self)
        menu = QMenu()
        a_open = QAction("Open Chess Alien", menu)
        a_open.triggered.connect(self._tray_open)
        self.a_hide = QAction("Hide Chess Alien", menu)
        self.a_hide.triggered.connect(lambda: self.show_app() if getattr(self, "_hidden", False) else self.hide_app())
        self.a_pause = QAction("Pause scanning", menu)
        self.a_pause.triggered.connect(self._tray_pause)
        a_min = QAction("Minimise to corner", menu)
        a_min.triggered.connect(lambda: (self.collapse() if self.isVisible() else None))
        a_quit = QAction("Quit", menu)
        a_quit.triggered.connect(self.quit)
        for a in (a_open, self.a_hide, self.a_pause, a_min):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(a_quit)
        self._tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Chess Alien")
        self.tray.activated.connect(lambda r: self._tray_open() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def hide_app(self):
        """Take Chess Alien off the screen without closing it: scanning and the move highlight keep working."""
        if not QSystemTrayIcon.isSystemTrayAvailable():  # e.g. some Linux desktops: no tray = no way back, so just minimise
            self.showMinimized()
            return
        self._hidden_from = "pill" if self.pill.isVisible() else "window"
        self._hidden = True
        self.pill.hide()
        self.hide()
        self.ghost.hide()
        self.a_hide.setText("Show Chess Alien")
        self.tray.showMessage("Chess Alien is hidden", "Still running. Click the tray icon to show it again.", QSystemTrayIcon.Information, 2500)

    def show_app(self):
        self._hidden = False
        self.a_hide.setText("Hide Chess Alien")
        if getattr(self, "_hidden_from", "window") == "pill":
            self.pill.fade_in()
        else:
            self.show()
            self.activateWindow()
            self.raise_()

    def _tray_open(self):
        if getattr(self, "_hidden", False):
            self.show_app()
            return
        if self.pill.isVisible():
            self.expand()
        elif not self.isVisible():
            self.show()
        self.activateWindow()
        self.raise_()

    def _tray_pause(self):
        on = not self.play.scanning
        self.play.set_scanning(on)
        self.worker.set_scanning(on)
        self.a_pause.setText("Pause scanning" if on else "Resume scanning")
        if not on:
            self.overlay.clear()
            self._snap = ({}, None)

    def _autostart(self):
        if not self.play.scanning:
            self.play.set_scanning(True)
            self.worker.set_scanning(True)

    # ------------------------------------------------------------------ layout
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.titlebar = QWidget()
        self.titlebar.setFixedHeight(56)
        tl = QHBoxLayout(self.titlebar)
        tl.setContentsMargins(18, 8, 12, 8)
        tl.setSpacing(8)
        self.logo = LogoMark(self.T, size=36, width=3.0)
        tl.addWidget(self.logo)
        name = QLabel("CHESS ALIEN")
        name.setStyleSheet("font-size: 17px; font-weight: 500; letter-spacing: 2px;")
        tl.addWidget(name)
        tl.addStretch()
        self.btn_hide = IconButton(self.T, "hide", "Hide (keeps running; click the tray icon to bring it back)", size=38, icon_size=20)
        self.btn_hide.clicked.connect(self.hide_app)
        tl.addWidget(self.btn_hide)
        self.btn_min = IconButton(self.T, "minimize", "Minimise to corner", size=38, icon_size=20)
        self.btn_min.clicked.connect(self.collapse)
        self.btn_full = IconButton(self.T, "fullscreen", "Full screen (F11)", size=38, icon_size=20)
        self.btn_full.clicked.connect(self.toggle_fullscreen)
        tl.addWidget(self.btn_full)
        self.btn_close = IconButton(self.T, "close", "Close", size=38, icon_size=20, danger=True)
        self.btn_close.clicked.connect(self.quit)
        tl.addWidget(self.btn_min)
        tl.addWidget(self.btn_close)
        root.addWidget(self.titlebar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root.addLayout(body, 1)

        side = QWidget()
        side.setFixedWidth(92)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(4, 10, 4, 14)
        sl.setSpacing(10)
        body.addWidget(side)
        self.stack = FadeStack()
        body.addWidget(self.stack, 1)

        self.play = PlayPage(self)
        self.capture = CapturePage(self)
        self.custom = CustomizePage(self)
        self.settings_page = SettingsPage(self)
        self.about = AboutPage(self)
        self.history_page = HistoryPage(self)
        attach_customization(self.custom, self)
        pages = [self.play, self.capture, self.history_page, self.custom, self.settings_page, self.about]
        self.tab_btns = []
        for i, ((key, ic, text), page) in enumerate(zip(TABS, pages)):
            self.stack.addWidget(page)
            tb = TabButton(self.T, ic, text)
            tb.btn.clicked.connect(lambda _=False, i=i: self.select_tab(i))
            sl.addWidget(tb, 0, Qt.AlignHCenter)
            self.tab_btns.append(tb)
        sl.addStretch()
        self.select_tab(0)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(16, 16)
        self.grip.setStyleSheet("background: transparent;")
        QShortcut(QKeySequence(Qt.Key_F11), self, activated=self.toggle_fullscreen)

        # wiring
        self.play.startToggled.connect(self.on_start_toggled)
        self.play.eloChanged.connect(self.set_elo)
        self.capture.detectClicked.connect(self.detect_now)
        self.capture.pickClicked.connect(self.pick_region)
        self.capture.resetClicked.connect(self.clear_region)
        self.capture.resetPiecesClicked.connect(self.reset_pieces)
        self.settings_page.reloadModel.connect(self._reload_model)
        n = len(QGuiApplication.screens())
        self.capture.set_monitors(n, self.S.monitor)

    def select_tab(self, i: int):
        self.stack.setCurrentIndex(i)
        for j, tb in enumerate(self.tab_btns):
            tb.btn.setChecked(j == i)

    # ------------------------------------------------------------------ painting / style
    def _restyle(self):
        s = self.T.s
        self.app.setStyleSheet(th.qss(s))
        if hasattr(self, "tray"):
            self.tray.setIcon(icons.logo_icon(*logo_colors(self.T)))
        self.setWindowIcon(icons.logo_icon(*logo_colors(self.T)))
        self.S.scheme = self.T.key
        self.S.save()
        self.update()

    def paintEvent(self, e):
        s = self.T.s
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = 0 if self.isFullScreen() else 20
        p.setPen(QPen(QColor(s.border), 1.5))
        p.setBrush(QColor(s.bg))
        p.drawRoundedRect(r, rad, rad)
        # sidebar + titlebar tint
        from PySide6.QtGui import QPainterPath

        path = QPainterPath()
        path.addRoundedRect(r, rad, rad)
        p.setClipPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(s.panel))
        p.drawRect(QRectF(0, 0, self.width(), 56))
        p.drawRect(QRectF(0, 56, 92, self.height()))
        p.setBrush(QColor(s.border))
        p.drawRect(QRectF(0, 55, self.width(), 1))
        p.drawRect(QRectF(92, 56, 1, self.height()))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 56 and not self.isFullScreen():
            h = self.windowHandle()
            if h:
                h.startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 56:
            self.toggle_fullscreen()

    # ------------------------------------------------------------------ full screen / resize
    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            if getattr(self, "_pre_full", None):
                self.setGeometry(self._pre_full)
        else:
            self._pre_full = self.geometry()
            self.showFullScreen()
        self._sync_full_ui()

    def _sync_full_ui(self):
        full = self.isFullScreen()
        self.btn_full.icon_name = "restore" if full else "fullscreen"
        self.btn_full.setToolTip("Exit full screen (F11)" if full else "Full screen (F11)")
        self.btn_full.update()
        self.grip.setVisible(not full)
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "grip"):
            self.grip.move(self.width() - self.grip.width() - 4, self.height() - self.grip.height() - 4)
            self.grip.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_intro_done", False):  # first show: fade the window in and draw the logo
            self._intro_done = True
            self.setWindowOpacity(0.0)
            fa = QPropertyAnimation(self, b"windowOpacity", self)
            fa.setDuration(380)
            fa.setStartValue(0.0)
            fa.setEndValue(1.0)
            fa.setEasingCurve(QEasingCurve.OutCubic)
            fa.start()
            self._fade_in = fa
            from .widgets import cascade

            QTimer.singleShot(60, lambda: cascade(self.play))

    # ------------------------------------------------------------------ settings actions
    def set_scheme(self, key):
        self.T.set(key)

    def set_elo(self, elo: int):
        elo = max(400, min(3500, int(elo)))
        self.S.elo = elo
        self.S.save()
        self.play.elo.setValue(elo)
        self.pill.elo.set_elo(elo)

    def set_autoplay(self, on: bool):
        on = bool(on)
        if on and not self.S.autoplay_warned:  # one-time reminder before the app starts clicking for the user
            from PySide6.QtWidgets import QMessageBox

            ans = QMessageBox.question(
                self, "Turn on Auto-play?",
                "Auto-play moves your mouse and clicks the suggested move for you.\n\nUse it for practice, bot games and analysis only. "
                "Using it against real people in rated games breaks chess.com / lichess rules and can get your account closed.\n\n"
                "Press Esc at any time to stop it.")
            if ans != QMessageBox.Yes:
                on = False
            else:
                self.S.autoplay_warned = True
        self.S.autoplay = on
        self.S.save()
        for t in (self.play.ap, self.pill.ap):  # keep both switches in step without re-triggering
            if t.isChecked() != on:
                t.blockSignals(True)
                t.setChecked(on)
                t._pos = 1.0 if on else 0.0
                t.update()
                t.blockSignals(False)
        self._refresh_overlay_now()

    def set_autoplay_overlay(self, on: bool):
        self.S.autoplay_overlay = bool(on)
        self.S.save()
        self._refresh_overlay_now()

    def _refresh_overlay_now(self):
        st = getattr(self.worker, "_last_state", None) or {}
        self.on_state(st) if st else self.overlay.clear()

    def set_opening(self, key: str):
        self.S.opening = key or "auto"
        self.S.save()
        self.play.opening.set_current(self.S.opening)
        self.pill.opening.set_current(self.S.opening)

    def set_capture_hidden(self, on: bool):
        from . import capture_guard

        self.S.hide_from_capture = bool(on)
        self.S.save()
        capture_guard.set_enabled(bool(on))
        self.overlay.capture_hidden = capture_guard.exclude(self.overlay) if self.overlay.isVisible() else bool(on)

    def overlay_refresh(self):
        self.overlay.update()

    def _model_info(self):
        path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "models", "alienbot.pt"))
        if os.path.exists(path):
            kb = os.path.getsize(path) / 1e6
            self.settings_page.set_model_info(f"Loaded {os.path.basename(path)} ({kb:.1f} MB). Trained on Elo 600-2800.")
        else:
            self.settings_page.set_model_info("No model file found in models/. Run alienbot.train.train first.")

    def _reload_model(self):
        self.worker.request_reload_model()
        self._model_info()

    # ------------------------------------------------------------------ capture actions
    def on_start_toggled(self, on: bool):
        self.worker.set_scanning(on)
        if not on:
            self.overlay.clear()
            self._snap = ({}, None)

    def detect_now(self):
        self.S.region = []
        self.S.region_locked = False
        self.worker.request_detect()
        if not self.play.scanning:
            self.play.set_scanning(True)
            self.worker.set_scanning(True)

    def clear_region(self):
        self.S.region = []
        self.S.region_locked = False
        self.S.save()
        self.capture.set_region([])
        self.worker.request_reset()
        self.overlay.clear()

    def reset_pieces(self):
        try:
            if os.path.exists(TEMPLATES_PATH):
                os.remove(TEMPLATES_PATH)
        except OSError:
            pass
        self.worker.reload_templates()

    def pick_region(self):
        from .picker import RegionPicker

        self.hide_for_pick = True
        was_visible = self.isVisible()
        self.hide()
        QApplication.processEvents()
        self.picker = RegionPicker()
        self.picker.picked.connect(lambda rect: self._region_picked(rect, was_visible))
        self.picker.cancelled.connect(lambda: self.show() if was_visible else None)
        QTimer.singleShot(150, self.picker.start)

    def _region_picked(self, rect, was_visible):
        x, y, w, h = rect  # physical, absolute
        try:
            from ..capture.screen import Grabber

            g = Grabber()
            pad = int(0.06 * max(w, h))
            img = g.grab(self.S.monitor, (max(0, x - pad), max(0, y - pad), w + 2 * pad, h + 2 * pad))
            g.close()
            r = find_board(img, down=2)
            if r is not None:
                x, y, side = max(0, x - pad) + r.x, max(0, y - pad) + r.y, r.size
            else:
                side = min(w, h)
        except Exception:
            side = min(w, h)
        self.S.region = [int(x), int(y), int(side)]
        self.S.region_locked = True
        self.S.save()
        self.capture.set_region(self.S.region)
        self.overlay.set_region(*self.S.region)
        self.worker.request_reset()
        if was_visible:
            self.show()
            self.select_tab(1)

    def on_region(self, x, y, size):
        self.S.save()
        self.capture.set_region([x, y, size])
        self.overlay.set_region(x, y, size)

    def ask_opponent(self):
        from .dialogs import OpponentDialog

        if getattr(self, "_opp_dlg", None) is not None:
            return
        dlg = OpponentDialog(self.T, self.S.elo)
        self._opp_dlg = dlg

        def done(val):
            self._opp_dlg = None
            if val is not None:
                self.set_elo(val)
            self.worker.opponent_ready()

        dlg.finished_with.connect(done)
        dlg.popup()

    def on_state(self, st: dict):
        self.history.feed(st)
        self.play.set_state(st)
        self.pill.set_state(st)
        if st.get("board") and st.get("my_color") is not None:
            self.my_color = bool(st["my_color"])
            from ..engine.openings import decode

            o = decode(self.S.opening)
            if o is not None and o.user_color != self.my_color:  # e.g. a Black opening while playing White
                self.set_opening("auto")
        if st.get("status") == "need_opponent":
            self.ask_opponent()
        if "flipped" in st and st.get("board"):
            self.capture.set_orientation(st["flipped"], st.get("my_color"))
        sg = st.get("sugg")
        if st.get("status") == "mymove" and sg and st.get("region") and (not self.S.autoplay or self.S.autoplay_overlay):
            self.overlay.set_region(*st["region"])
            self.overlay.show_move(sg[0], sg[1], sg[2], st.get("flipped", False))
        else:
            self.overlay.clear()
        self._snap = (self.overlay.tints(), self.overlay.badge_square())

    # ------------------------------------------------------------------ minimise-to-corner
    def _target_rect(self) -> QRect:
        scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        return QRect(scr.right() - PILL_W - 16, scr.top() + 16, PILL_W, PILL_H)

    def collapse(self):
        if not self.S.minimize_to_corner:
            self.showMinimized()
            return
        if self._anim and self._anim.state() == QParallelAnimationGroup.Running:
            return
        if self.isFullScreen():
            self.showNormal()
            if getattr(self, "_pre_full", None):
                self.setGeometry(self._pre_full)
            self._sync_full_ui()
        self._saved_geo = self.geometry()
        self._saved_pm = self.grab()
        tgt = self._target_rect()
        g = self.ghost
        g.pm = self._saved_pm
        g.radius = 20
        g.setGeometry(self._saved_geo)
        g.setWindowOpacity(1.0)
        g.show()
        self.hide()
        self._anim = self._fly(self._saved_geo, tgt, 1.0, 0.0, 420)
        self._anim.finished.connect(self._collapsed)
        self._anim.start()

    def _fly(self, a: QRect, b: QRect, o0: float, o1: float, ms: int) -> QParallelAnimationGroup:
        grp = QParallelAnimationGroup(self)
        ga = QPropertyAnimation(self.ghost, b"geometry")
        ga.setDuration(ms)
        ga.setStartValue(a)
        ga.setEndValue(b)
        ga.setEasingCurve(QEasingCurve.InOutCubic)
        oa = QPropertyAnimation(self.ghost, b"windowOpacity")
        oa.setDuration(ms)
        oa.setStartValue(o0)
        oa.setEndValue(o1)
        oa.setEasingCurve(QEasingCurve.InQuad if o1 < o0 else QEasingCurve.OutQuad)
        grp.addAnimation(ga)
        grp.addAnimation(oa)
        return grp

    def _collapsed(self):
        self.ghost.hide()
        self.pill.move(self._target_rect().topLeft())
        self.pill.elo.set_elo(self.S.elo)
        self.pill.opening.set_current(self.S.opening)
        self.pill.fade_in()

    def expand(self):
        if self._saved_geo is None:
            self.pill.hide()
            self.show()
            return
        tgt = self._saved_geo
        self.pill.hide()
        g = self.ghost
        g.pm = self._saved_pm
        start = QRect(self.pill.geometry())
        g.setGeometry(start)
        g.setWindowOpacity(0.0)
        g.show()
        self._anim = self._fly(start, tgt, 0.0, 1.0, 380)
        self._anim.finished.connect(self._expanded)
        self._anim.start()

    def _expanded(self):
        self.setGeometry(self._saved_geo)
        self.show()
        self.activateWindow()
        self.raise_()
        self.ghost.hide()

    # ------------------------------------------------------------------ lifecycle
    def quit(self):
        self.history.flush()
        self.S.save()
        if hasattr(self, 'tray'):
            self.tray.hide()
        self.overlay.hide()
        self.pill.hide()
        self.worker.stop()
        self.worker.wait(2000)
        self.app.quit()

    def closeEvent(self, e):
        self.quit()
        e.accept()
