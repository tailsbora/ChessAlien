import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
"""End-to-end smoke test on the real desktop: a fake 'chess site' window plays a scripted game while the real app
scans the screen. Saves desktop screenshots (with the overlay) to data/e2e_*.png."""
import os, sys, time
import chess, mss, numpy as np
from PIL import Image
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from tests.render import render

FLIPPED = "--black" in sys.argv
app = QApplication(sys.argv); app.setFont(QFont("Segoe UI", 10))
from alienbot.ui.main_window import MainWindow

win = MainWindow(app)
win.S.region = []
win.S.ask_opponent = '--ask' in sys.argv
win.show()
win.move(60, 60)
T0 = __import__('time').time()

SIZE = 480
site = QLabel(); site.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
site.setFixedSize(SIZE, SIZE)
board = chess.Board()
def paint():
    a = render(board, SIZE, flipped=FLIPPED)
    qi = QImage(a.data, SIZE, SIZE, 3 * SIZE, QImage.Format_RGB888).copy()
    site.setPixmap(QPixmap.fromImage(qi))
paint(); site.move(1180, 200); site.show()

script = ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6"]
if FLIPPED:
    script = ["e4"] + script[1:]
def shot(name):
    with mss.mss() as s:
        im = s.grab(s.monitors[1])
        Image.frombytes("RGB", im.size, im.bgra, "raw", "BGRX").save(os.path.join(ROOT, "data", name))

# no manual start: the app must auto-start and auto-detect
steps = [(9000, "e2e_1_start.png")]
t = [0]
import time as _t
adv = {"t": None, "san": None}
def advance():
    if script:
        adv["san"] = script[0]; board.push_san(script.pop(0)); paint(); adv["t"] = _t.time()
def poll():
    if adv["t"] and win.overlay.isVisible() and win.overlay.frm is not None and win.play.status.text() == "Your move":
        print(f"  latency after {adv['san']}: {(_t.time()-adv['t'])*1000:.0f} ms", flush=True); adv["t"] = None
pt = QTimer(); pt.timeout.connect(poll); pt.start(15)
def tick():
    t[0] += 1
    if t[0] == 1: print('first overlay shown after (s):', getattr(win, '_first', None), flush=True)
    if t[0] == 2 and getattr(win, '_opp_dlg', None) is not None:
        print('dialog shown; answering 400', flush=True); win._opp_dlg._done(400)
    if t[0] == 1: pass
    if t[0] == 8:
        site.move(site.x() + 37, site.y() + 23); print('moved board window', flush=True)
    if t[0] in (3, 5, 7, 9, 11, 13):
        advance()
    if t[0] in (4, 6, 8, 10, 12, 14):
        print(t[0], board.fen(), win.play.status.text(), win.play.move_big.text(), win.play.move_meta.text(), flush=True)
    if t[0] == 15:
        win.quit()
timer = QTimer(); timer.timeout.connect(tick); timer.start(4000)
sys.exit(app.exec())
