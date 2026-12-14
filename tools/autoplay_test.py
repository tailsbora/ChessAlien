r"""Auto-play mouse test: a 8x8 test board records where the real pointer clicks.

.venv\Scripts\python tools\autoplay_test.py

For white/black orientation, a set of moves (incl. promotion), several Windows pointer-speed settings, mouse
acceleration on/off and several move-speed multipliers it checks that the 1st click lands on the start square and the
2nd on the end square (and the user-takeover / Esc aborts). Windows mouse settings are restored afterwards.
"""
import ctypes
import sys
import time

import chess
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from alienbot.autoplay import Mouse, play_move, square_center

u = ctypes.windll.user32
SPI_GETMOUSE, SPI_SETMOUSE, SPI_GETMOUSESPEED, SPI_SETMOUSESPEED = 0x3, 0x4, 0x70, 0x71


class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setGeometry(220, 120, 640, 640)
        self.clicks = []
        self.flipped = False

    def paintEvent(self, e):
        p = QPainter(self)
        c = self.width() / 8
        for r in range(8):
            for f in range(8):
                p.fillRect(QRect(int(f * c), int(r * c), int(c) + 1, int(c) + 1), QColor("#eeeed2" if (r + f) % 2 == 0 else "#769656"))

    def mousePressEvent(self, e):
        c = self.width() / 8
        col, row = int(e.position().x() // c), int(e.position().y() // c)
        f, r = (7 - col, row) if self.flipped else (col, 7 - row)
        self.clicks.append(chess.square(f, r))


def get_mouse():
    a = (ctypes.c_int * 3)()
    u.SystemParametersInfoW(SPI_GETMOUSE, 0, a, 0)
    s = ctypes.c_int()
    u.SystemParametersInfoW(SPI_GETMOUSESPEED, 0, ctypes.byref(s), 0)
    return list(a), s.value


def set_mouse(accel_on, speed):
    a = (ctypes.c_int * 3)(6, 10, 1) if accel_on else (ctypes.c_int * 3)(0, 0, 0)
    u.SystemParametersInfoW(SPI_SETMOUSE, 0, a, 0)
    u.SystemParametersInfoW(SPI_SETMOUSESPEED, 0, ctypes.c_void_p(speed), 0)


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    w = Board()
    w.show()
    for _ in range(20):
        app.processEvents(); time.sleep(0.02)
    dpr = w.devicePixelRatio()
    tl = w.mapToGlobal(w.rect().topLeft())
    region = (int(tl.x() * dpr), int(tl.y() * dpr), int(w.width() * dpr))
    print("dpr", dpr, "region", region)
    saved = get_mouse()
    m = Mouse()
    cases = [("e2e4", False), ("g1f3", False), ("e7e5", True), ("b8c6", True), ("e1g1", False), ("a7a8q", False), ("h2h1", True), ("d4d5", False)]
    fails = total = 0
    try:
        for accel in (True, False):
            for ptr in (1, 6, 10, 20):
                for spd in (0.5, 1.0, 3.0):
                    set_mouse(accel, ptr)
                    for uci, fl in cases:
                        mv = chess.Move.from_uci(uci)
                        w.flipped = fl
                        w.clicks.clear()
                        u.SetCursorPos(region[0] + 3, region[1] + 3)
                        t0 = time.time()
                        out = []
                        QTimer.singleShot(0, lambda: None)
                        # run the move, pumping Qt events from the sleep hook so the board sees every click
                        def sl(s):
                            end = time.time() + s
                            while time.time() < end:
                                app.processEvents(); time.sleep(0.002)
                        res = play_move(m, region, fl, mv.from_square, mv.to_square, mv.promotion is not None, speed=spd, sleep=sl)
                        sl(0.05)
                        need = [mv.from_square, mv.to_square] + ([mv.to_square] if mv.promotion else [])
                        ok = res == "ok" and w.clicks == need
                        total += 1
                        if not ok:
                            fails += 1
                            print("FAIL", uci, "flipped" if fl else "", f"accel={accel} ptr={ptr} spd={spd}", res, w.clicks, "wanted", need)
                    print(f"accel={accel!s:5} pointer={ptr:2d} speed x{spd}: done  ({time.time() - t0:.2f}s last move)")
        # user takeover: a thread-free simulation - a fake mouse that gets 'moved by the user' mid-glide
        class Fake(Mouse):
            n = 0
            def pos(self):
                Fake.n += 1
                p = super().pos()
                return (p[0] + 60, p[1]) if Fake.n == 6 else p
        w.clicks.clear()
        r = play_move(Fake(), region, False, chess.E2, chess.E4, sleep=lambda s: (app.processEvents(), time.sleep(s)))
        total += 1
        if not (r.startswith("aborted") and not w.clicks):
            fails += 1
            print("FAIL takeover", r, w.clicks)
        else:
            print("takeover abort OK:", r)
        # cancel (position changed)
        w.clicks.clear()
        r = play_move(m, region, False, chess.E2, chess.E4, cancel=lambda: True)
        total += 1
        if not (r.startswith("aborted") and not w.clicks):
            fails += 1
            print("FAIL cancel", r)
        else:
            print("cancel abort OK:", r)
    finally:
        set_mouse(bool(saved[0][2]), saved[1])
        u.SystemParametersInfoW(SPI_SETMOUSE, 0, (ctypes.c_int * 3)(*saved[0]), 0)
        print("restored mouse settings", get_mouse())
    print(f"\n{total - fails}/{total} passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
