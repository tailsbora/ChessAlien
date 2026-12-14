r"""Whole-worker auto-play test on a fake screen with a fake mouse that behaves like a click-to-move chess GUI.
.venv\Scripts\python -m tools.e2e_autoplay [black] [flaky] [secs]
 flaky = the GUI sometimes ignores the 2nd click (leaves the piece selected) or the whole 1st attempt, to exercise the retry logic."""
import os, random, sys, tempfile, threading, time
os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="ab_ap_")
import chess, numpy as np
from PySide6.QtCore import QCoreApplication, QTimer
import alienbot.service as svc
from alienbot.config import Settings
from tests.render import render

ARGS = [a.lower() for a in sys.argv[1:]]
BLACK, FLAKY = "black" in ARGS, "flaky" in ARGS
SECS = next((int(a) for a in ARGS if a.isdigit()), 40)
ME = chess.BLACK if BLACK else chess.WHITE
W, H, SIZE, POS = 1100, 760, 480, (150, 100)
BG = np.full((H, W, 3), (38, 36, 34), np.uint8)
board, lock, hl = chess.Board(), threading.Lock(), [()]
rng = random.Random(3)

def screen():
    with lock:
        f = BG.copy()
        f[POS[1]:POS[1] + SIZE, POS[0]:POS[0] + SIZE] = render(board, SIZE, BLACK, highlight=hl[0])
        return f

class FakeGrab:
    def monitors(self): return [{"left": 0, "top": 0, "width": W, "height": H}] * 2
    def grab(self, mi=1, region=None):
        f = screen()
        if region is None: return f
        x, y, w, h = region
        return f[max(0, y):y + h, max(0, x):x + w].copy()
    def close(self): pass
svc.Grabber = FakeGrab

def apply(mv):
    with lock:
        board.push(mv); hl[0] = (mv.from_square, mv.to_square)

def opp_move():
    if board.turn != ME and not board.is_game_over():
        apply(rng.choice(list(board.legal_moves)))

class FakeMouse:
    """pointer + a click-to-move GUI: select own piece, click target -> move."""
    def __init__(self):
        self.p = (5, 5); self.sel = None; self.clicks = []; self.moves = 0; self.drop1 = FLAKY; self.attempts = 0
    def pos(self): return self.p
    def move(self, x, y): self.p = (x, y)
    def esc_down(self): return False
    def up(self): pass
    def down(self):
        x, y = self.p
        c = SIZE / 8
        col, row = int((x - POS[0]) // c), int((y - POS[1]) // c)
        if not (0 <= col < 8 and 0 <= row < 8): return
        f, r = (7 - col, row) if BLACK else (col, 7 - row)
        sq = chess.square(f, r)
        self.clicks.append(chess.square_name(sq))
        with lock:
            turn_ok = board.turn == ME
            pc = board.piece_at(sq)
        if not turn_ok: return
        if self.sel is None:
            if pc and pc.color == ME:
                self.sel = sq
            return
        if sq == self.sel: self.sel = None; return        # clicking the selected piece deselects it
        if pc and pc.color == ME: self.sel = sq; return    # re-select another own piece
        mv = chess.Move(self.sel, sq)
        with lock:
            pawn = board.piece_type_at(self.sel) == chess.PAWN
        if pawn and chess.square_rank(sq) in (0, 7): mv.promotion = chess.QUEEN
        with lock:
            legal = mv in board.legal_moves
        if FLAKY and legal and self.drop1:    # first full attempt: the GUI swallows the destination click
            self.drop1 = False; return
        if legal:
            self.sel = None; self.moves += 1
            apply(mv)
            threading.Timer(0.45, opp_move).start()
        else:
            self.sel = None

app = QCoreApplication(sys.argv)
S = Settings(); S.region = []; S.last_region = []; S.autoplay = True; S.autoplay_speed = 3.0
w = svc.CaptureWorker(S, lambda: ({}, None))
fm = FakeMouse(); w.mouse = fm
w.set_scanning(True); w.start()
if BLACK: threading.Timer(2.0, opp_move).start()
QTimer.singleShot(SECS * 1000, app.quit)
app.exec()
S.autoplay = False; w.stop(); w.wait(3000)
plies = len(board.move_stack)
bad = [m for m in board.move_stack]  # every pushed move was legal by construction (apply only legal)
print(f"colour={'black' if BLACK else 'white'} flaky={FLAKY}: our moves played by clicks: {fm.moves}, plies {plies}, clicks {len(fm.clicks)}")
ok = fm.moves >= 5 and plies >= 2 * fm.moves - 1
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
