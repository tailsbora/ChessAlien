"""Render the History tab (list + review + customization card) with a synthetic analysed game into PNGs.
usage: python tools/history_shots.py OUTDIR [scheme]"""
import os
import random
import sys
import tempfile
import time

home = tempfile.mkdtemp(prefix="alienbot_hist_")
os.environ["ALIENBOT_HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import chess
import chess.engine
from PySide6.QtWidgets import QApplication

out = sys.argv[1]
scheme = sys.argv[2] if len(sys.argv) > 2 else "chesscom"
os.makedirs(out, exist_ok=True)

app = QApplication(sys.argv)
from alienbot import app as appmod
from alienbot import theme as th
from alienbot.engine.stockfish import find_stockfish
from alienbot.history import store
from alienbot.history.analysis import Analyzer

app.setFont(__import__("PySide6.QtGui", fromlist=["QFont"]).QFont(appmod.load_fonts(), 10))

# --- a game with some inaccuracies on both sides
rng = random.Random(5)
eng = chess.engine.SimpleEngine.popen_uci(find_stockfish())
b = chess.Board()
moves = []
while not b.is_game_over() and len(moves) < 44:
    if rng.random() < (0.22 if b.turn == chess.BLACK else 0.10):
        mv = rng.choice(list(b.legal_moves))
    else:
        mv = eng.play(b, chess.engine.Limit(time=0.03)).move
    moves.append(mv.uci())
    b.push(mv)
eng.quit()
rec = store.GameRecord(id="20261213-120000", started=time.time() - 3600, ended=time.time() - 3000, moves=moves, my_color=True, result="1-0", opponent="Gumbie17")
done = []
a = Analyzer(rec, lambda r, f: None, lambda r, res, err: (setattr(r, "analysis", res), done.append(err)), ms=60)
a.start()
a.join()
assert rec.analysis, done
rec.save()
print("analysed", len(moves), "plies", rec.analysis["white"]["accuracy"], rec.analysis["black"]["accuracy"], rec.analysis["white"]["counts"])

if "sprites" in sys.argv:
    import cv2

    from alienbot.capture.board_detect import find_board
    from alienbot.history.pieces import extract_sprites, save_sprites

    im = cv2.cvtColor(cv2.imread(os.path.join(os.path.dirname(__file__), "..", "tests", "fixtures", "user_classic_start.png")), cv2.COLOR_BGR2RGB)
    r = find_board(im, down=3)
    save_sprites(extract_sprites(im[r.y:r.y + r.size, r.x:r.x + r.size], chess.STARTING_BOARD_FEN, False))
from alienbot.ui.history_page import HistoryPage, attach_customization
from alienbot.history.controller import HistoryController


class Win:
    pass


w = Win()
w.T = th.ThemeManager(scheme)
w.history = HistoryController()
app.setStyleSheet(th.qss(w.T.s))
page = HistoryPage(w)
page.resize(980, 640)
page.setStyleSheet(f"background:{w.T.s.bg};")
page.show()
app.processEvents()
page.grab().save(os.path.join(out, "list.png"))
page.open_game(rec.id)
app.processEvents()
page.grab().save(os.path.join(out, "review_summary.png"))
page.review.goto(14)
page.review._show("moves")
app.processEvents()
page.grab().save(os.path.join(out, "review_moves.png"))
# worst move
per = rec.analysis["moves"]
worst = max(range(len(per)), key=lambda i: per[i]["loss"])
page.review.goto(worst + 1)
app.processEvents()
page.grab().save(os.path.join(out, "review_worst.png"))
print("worst", worst + 1, per[worst])
from alienbot.ui.pages import CustomizePage


class W2(Win):
    pass


w.S = __import__("alienbot.config", fromlist=["Settings"]).Settings()
w.overlay_refresh = lambda: None
w.set_scheme = lambda k: None
cp = CustomizePage(w)
attach_customization(cp, w)
cp.resize(980, 900)
cp.show()
app.processEvents()
cp.grab().save(os.path.join(out, "custom.png"))
print("ok", home)
