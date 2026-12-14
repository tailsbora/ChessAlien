"""Whole-worker replay with a fake screen: measures opponent-move -> suggestion latency and proves auto-recovery
(blank screen = lost connection, board moved on screen, many plies at once) without any user action.
Run: .venv\\Scripts\\python -m tools.e2e_latency"""
import os, random, sys, tempfile, time
os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="ab_lat_")
import chess, numpy as np
from PySide6.QtCore import QCoreApplication, QTimer
import alienbot.service as svc
from alienbot.config import Settings
from tests.render import render

W, H = 1100, 760
BG = np.full((H, W, 3), (38, 36, 34), np.uint8)
board = chess.Board()
pos = [150, 100]
blank_until = [0.0]
SIZE = 480
state = {"hl": ()}

def screen():
    if time.time() < blank_until[0]:
        return np.full((H, W, 3), (200, 200, 200), np.uint8)  # connection lost / page reloading
    f = BG.copy()
    x, y = pos
    f[y:y + SIZE, x:x + SIZE] = render(board, SIZE, False, highlight=state["hl"])
    return f

class Fake:
    def monitors(self): return [{"left": 0, "top": 0, "width": W, "height": H}, {"left": 0, "top": 0, "width": W, "height": H}]
    def grab(self, mi=1, region=None):
        f = screen()
        if region is None: return f
        x, y, w, h = region
        return f[max(0, y):y + h, max(0, x):x + w].copy()
    def close(self): pass
svc.Grabber = Fake
_fb = svc.find_board
def fb(img, *a, **k):
    r = _fb(img, *a, **k)
    print('  find_board', img.shape, k, '->', r and (r.x, r.y, r.size), 'screen pos', pos, flush=True)
    return r
svc.find_board = fb

app = QCoreApplication(sys.argv)
S = Settings(); S.region = []; S.last_region = []
w = svc.CaptureWorker(S, lambda: ({}, None))
rng = random.Random(5)
log = []
t_opp = [None]
lat = []
pending = {"sugg": None}

def apply(mv):
    board.push(mv); state["hl"] = (mv.from_square, mv.to_square)

def opp_move():
    if board.is_game_over(): return
    apply(rng.choice(list(board.legal_moves)))
    t_opp[0] = time.time()

def on(d):
    st = d.get("status"); sg = d.get("sugg")
    if st == "mymove" and sg and board.turn == chess.WHITE and d.get("fen") == board.fen():
        if t_opp[0] is not None:
            lat.append(time.time() - t_opp[0]); t_opp[0] = None
            print(f"  latency opp-move -> suggestion: {lat[-1]*1000:.0f} ms", flush=True)
        mv = chess.Move.from_uci(sg[3])
        def play():
            if board.turn == chess.WHITE and board.fen() == d.get("fen"):
                apply(mv); QTimer.singleShot(450, opp_move)
        QTimer.singleShot(350, play)
w.stateChanged.connect(on)
w.regionFound.connect(lambda *r: print('  region ->', r, flush=True))
w.set_scanning(True); w.start()

def blank(): print("== connection lost for 4 s", flush=True); blank_until[0] = time.time() + 4.0
def move_board(): print("== board moved on screen", flush=True); pos[:] = [320, 190]
def jump():
    print("== 4 plies appear at once (lag)", flush=True)
    for _ in range(4):
        if not board.is_game_over(): apply(rng.choice(list(board.legal_moves)))
    # keep it white's turn: if black to move, let a final opponent move happen
    t_opp[0] = time.time()
QTimer.singleShot(9000, blank)
QTimer.singleShot(16000, move_board)
QTimer.singleShot(23000, jump)
QTimer.singleShot(34000, app.quit)
app.exec()
w.stop(); w.wait(3000)
print("samples", len(lat), "median %.0f ms" % (1000 * float(np.median(lat))) if lat else "", "max %.0f ms" % (1000 * max(lat)) if lat else "")
print("final plies:", len(board.move_stack))
