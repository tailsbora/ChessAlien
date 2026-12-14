"""Game review: Stockfish evaluates every position, each move is graded the way chess.com's review does
(Brilliant / Great / Best / Excellent / Good / Book / Inaccuracy / Mistake / Miss / Blunder) and both sides get an accuracy.

Grading is done on win-percentage (the same lichess curve the bot already uses), measured from the mover's point of view:
    loss = win%(best line before the move) - win%(position after the move actually played)
`classify` / `accuracy_of` are pure functions on a list of evaluations, so they are unit-testable without an engine.
"""
from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass

import chess
import chess.engine

from ..engine.openings import OPENINGS
from ..engine.stockfish import accuracy as move_accuracy
from ..engine.stockfish import find_stockfish, win_pct

CLASSES = ["brilliant", "great", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder"]
LABEL = {
    "brilliant": "Brilliant", "great": "Great", "best": "Best", "excellent": "Excellent", "good": "Good", "book": "Book",
    "inaccuracy": "Inaccuracy", "mistake": "Mistake", "miss": "Miss", "blunder": "Blunder",
}
MATE_CP = 10000
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


# ------------------------------------------------------------------------------------------------ book positions
def _key(b: chess.Board) -> tuple:
    return (b.board_fen(), b.turn, b.castling_xfen())  # en-passant square left out: FEN round-trips drop it


def _book_keys() -> dict:
    out = {}
    for o in OPENINGS:
        b = chess.Board()
        for i, mv in enumerate(o.moves):
            b.push(mv)
            out.setdefault(_key(b), o.name)  # position AFTER the move: it is "book" when it appears in a known line
    return out


_BOOK: dict | None = None


def book_name(board: chess.Board) -> str | None:
    """Opening name when this position is on a known line."""
    global _BOOK
    if _BOOK is None:
        _BOOK = _book_keys()
    return _BOOK.get(_key(board))


# ------------------------------------------------------------------------------------------------ evaluation
@dataclass
class PosEval:
    cp: int  # centipawns from WHITE's point of view (mate = +-MATE_CP - distance)
    best: str | None  # engine's best move here (uci)
    second_cp: int | None = None  # white-POV score of the 2nd best line


def score_to_cp(sc: chess.engine.PovScore) -> int:
    w = sc.white()
    if w.is_mate():
        m = w.mate()
        return (MATE_CP - abs(m)) * (1 if m > 0 else -1)
    return int(w.score())


def wp(cp: int, color: bool) -> float:
    """Win percentage (0..100) for `color`."""
    v = win_pct(max(-1000, min(1000, cp)))
    return v if color == chess.WHITE else 100.0 - v


# ------------------------------------------------------------------------------------------------ grading
def _hanging_sacrifice(board_before: chess.Board, mv: chess.Move) -> bool:
    """True when the move leaves a minor piece or more en prise for nothing (the shape of a brilliant sacrifice)."""
    mover = board_before.turn
    b = board_before.copy()
    cap_value = VALUES.get(b.piece_type_at(mv.to_square), 0) if b.is_capture(mv) else 0
    b.push(mv)
    pc = b.piece_at(mv.to_square)
    if pc is None or VALUES[pc.piece_type] < 3:
        return False
    attackers = b.attackers(not mover, mv.to_square)
    if not attackers:
        return False
    defenders = b.attackers(mover, mv.to_square)
    low = min(VALUES[b.piece_type_at(a)] for a in attackers if b.piece_type_at(a) != chess.KING) if any(
        b.piece_type_at(a) != chess.KING for a in attackers) else 99
    if low == 99:
        return False
    return (not defenders and VALUES[pc.piece_type] - cap_value >= 3) or (low < VALUES[pc.piece_type] and VALUES[pc.piece_type] - low - cap_value >= 2)


def classify(boards: list[chess.Board], moves: list[chess.Move], evs: list[PosEval]) -> list[dict]:
    """One dict per move: {cls, loss, acc, best}. `evs[i]` is the evaluation of boards[i] (before move i)."""
    out = []
    prev_loss = 0.0
    for i, mv in enumerate(moves):
        b = boards[i]
        mover = b.turn
        before, after = evs[i], evs[i + 1]
        w_best = wp(before.cp, mover)
        w_after = wp(after.cp, mover)
        loss = max(0.0, w_best - w_after)
        is_best = before.best is not None and mv.uci() == before.best
        if is_best:
            loss = min(loss, 0.0 + loss * 0.0)  # playing the engine move is never a loss, whatever the next search says
        acc = move_accuracy(w_best, w_best - loss)
        cls = None
        board_after = boards[i + 1]
        if book_name(board_after) is not None and loss < 8.0 and i < 24:
            cls = "book"
        elif loss >= 25.0:
            cls = "blunder"
        elif loss >= 12.0:
            cls = "mistake"
        elif loss >= 5.0:
            cls = "inaccuracy"
        elif is_best or loss <= 0.3:
            cls = "best"
        elif loss <= 2.0:
            cls = "excellent"
        else:
            cls = "good"
        # a missed chance: our opponent just erred and we did not take what was on offer
        if cls in ("mistake", "blunder", "inaccuracy") and prev_loss >= 8.0 and w_best >= 60.0 and loss >= 8.0 and w_after < w_best - 8.0 and cls != "blunder":
            cls = "miss"
        if cls == "blunder" and prev_loss >= 12.0 and w_best >= 70.0 and w_after >= 35.0:
            cls = "miss"  # chess.com calls "I was winning and let it slip back to equal" a miss, not a blunder
        if cls in ("best", "excellent") and loss <= 2.0:
            second = before.second_cp
            if second is not None and is_best:
                gap = w_best - wp(second, mover)
                if gap >= 18.0 and w_best < 96.0 and w_best > 25.0:
                    cls = "great"
            if is_best and w_best >= 40.0 and w_after >= 45.0 and w_best < 92.0 and _hanging_sacrifice(b, mv):
                cls = "brilliant"
        out.append({"cls": cls, "loss": round(loss, 2), "acc": round(acc, 1), "best": before.best})
        prev_loss = loss
    return out


def accuracy_of(per_move: list[dict], mover_flags: list[bool], color: bool, w_curve: list[float]) -> float | None:
    """Lichess-style game accuracy: mean of the volatility-weighted and the harmonic mean of per-move accuracies."""
    idx = [i for i, c in enumerate(mover_flags) if c == color]
    if not idx:
        return None
    accs = [max(0.5, per_move[i]["acc"]) for i in idx]
    ws = []
    win = 4
    for i in idx:
        lo, hi = max(0, i - win), min(len(w_curve) - 1, i + win)
        seg = w_curve[lo:hi + 1]
        if len(seg) > 1:
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / len(seg))
        else:
            sd = 0.0
        ws.append(max(0.5, min(12.0, sd)))
    weighted = sum(a * w for a, w in zip(accs, ws)) / sum(ws)
    harmonic = len(accs) / sum(1.0 / a for a in accs)
    return round((weighted + harmonic) / 2.0, 1)


def estimate_rating(acc_pct: float | None, acpl: float | None) -> int | None:
    """Rough 'game rating' from the average centipawn loss (same shape of curve chess sites use; an estimate, not chess.com's)."""
    if acpl is None:
        return None
    r = 3200.0 * math.exp(-0.0105 * acpl) - 120.0
    return int(max(300, min(3200, round(r / 50.0) * 50)))


def phase_of(board: chess.Board, ply: int) -> str:
    """opening / middlegame / endgame (material + move number)."""
    minors = sum(len(board.pieces(t, c)) for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for c in (True, False))
    queens = len(board.pieces(chess.QUEEN, True)) + len(board.pieces(chess.QUEEN, False))
    npm = sum(VALUES[t] * len(board.pieces(t, c)) for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN) for c in (True, False))
    if ply < 20 and npm >= 50:
        return "opening"
    if npm <= 26 or (queens == 0 and npm <= 32):
        return "endgame"
    return "middlegame"


def summarize(start_fen: str, moves: list[str], evs: list[PosEval]) -> dict:
    """Full analysis dict stored in the game file."""
    boards = [chess.Board(start_fen)]
    mvs = [chess.Move.from_uci(u) for u in moves]
    for m in mvs:
        b = boards[-1].copy()
        b.push(m)
        boards.append(b)
    per = classify(boards, mvs, evs)
    movers = [boards[i].turn for i in range(len(mvs))]
    curve = [wp(e.cp, chess.WHITE) for e in evs]
    res = {"version": 2, "depth_note": "stockfish", "moves": per, "evals": [e.cp for e in evs], "best": [e.best for e in evs]}
    for color, key in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        idx = [i for i, c in enumerate(movers) if c == color]
        counts = {c: 0 for c in CLASSES}
        for i in idx:
            counts[per[i]["cls"]] += 1
        acpl = None
        if idx:
            losses = []
            for i in idx:
                before, after = evs[i].cp, evs[i + 1].cp
                s = 1 if color == chess.WHITE else -1
                losses.append(max(0, min(1000, s * before - s * after)) if per[i]["best"] != moves[i] else 0)
            acpl = sum(losses) / len(losses)
        acc = accuracy_of(per, movers, color, curve)
        res[key] = {"accuracy": acc, "counts": counts, "acpl": None if acpl is None else round(acpl, 1), "rating": estimate_rating(acc, acpl)}
    ph = {}
    for name in ("opening", "middlegame", "endgame"):
        accs = {True: [], False: []}
        for i, m in enumerate(per):
            if phase_of(boards[i], i) == name:
                accs[movers[i]].append(m["acc"])
        ph[name] = {("white" if c else "black"): (round(sum(v) / len(v), 1) if v else None) for c, v in accs.items()}
    res["phases"] = ph
    last_book = None
    for i, b in enumerate(boards[1:], 1):
        n = book_name(b)
        if n:
            last_book = n
    res["opening"] = last_book
    return res


# ------------------------------------------------------------------------------------------------ engine runner
class Analyzer(threading.Thread):
    """Analyses one game on a background thread (its own low-priority Stockfish, one thread, never while a game is live)."""

    def __init__(self, rec, on_progress, on_done, busy=lambda: False, ms: int = 110):
        super().__init__(daemon=True)
        self.rec, self.on_progress, self.on_done, self.busy, self.ms = rec, on_progress, on_done, busy, ms
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        path = find_stockfish()
        if not path:
            self.on_done(self.rec, None, "Stockfish not found")
            return
        eng = None
        try:
            kw = {"creationflags": 0x00004000 | 0x08000000} if os.name == "nt" else {}
            eng = chess.engine.SimpleEngine.popen_uci(path, **kw)
            eng.configure({"Threads": 1, "Hash": 64})
            boards = self.rec.boards()
            evs: list[PosEval] = []
            for i, b in enumerate(boards):
                while self.busy() and not self._cancel:  # never compete with a live game for the CPU
                    time.sleep(0.5)
                if self._cancel:
                    return
                if b.is_game_over():
                    outcome = b.outcome()
                    cp = 0 if outcome is None or outcome.winner is None else (MATE_CP if outcome.winner == chess.WHITE else -MATE_CP)
                    evs.append(PosEval(cp, None, None))
                else:
                    info = eng.analyse(b, chess.engine.Limit(time=self.ms / 1000.0, depth=18), multipv=2)
                    top = info[0]
                    pv = top.get("pv")
                    sec = score_to_cp(info[1]["score"]) if len(info) > 1 and "score" in info[1] else None
                    evs.append(PosEval(score_to_cp(top["score"]), pv[0].uci() if pv else None, sec))
                self.on_progress(self.rec, (i + 1) / len(boards))
            self.on_done(self.rec, summarize(self.rec.start_fen, self.rec.moves, evs), "")
        except Exception as e:  # engine crash etc.
            self.on_done(self.rec, None, str(e))
        finally:
            if eng is not None:
                try:
                    eng.quit()
                except Exception:
                    pass
