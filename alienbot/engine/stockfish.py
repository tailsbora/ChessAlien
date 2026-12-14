"""Stockfish-backed move chooser.

* Every suggestion is a near-best move: we ask for several lines, convert scores to win-probability and keep only
  moves whose accuracy (lichess formula) is >= profile.min_accuracy (92 % vs a 400, 99.5 % vs a 3500). Shortest forced mate always wins.
* Among those near-best moves we prefer the most aggressive one; how aggressive depends on the opponent's rating
  (400 -> ruthless attacks/trades, ~3000+ -> pure best move).
* The displayed percentage is the accuracy of the chosen move (95-100 %).
"""
from __future__ import annotations

import glob
import math
import os
from dataclasses import dataclass

import chess
import chess.engine

from .infer import Suggestion

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def find_stockfish() -> str | None:
    """STOCKFISH_PATH, a binary bundled in engines/, or one installed on the system (apt / brew / PATH)."""
    import shutil
    import sys

    env = os.environ.get("STOCKFISH_PATH")
    if env and os.path.isfile(env):
        return env
    skip = (".zip", ".tar", ".gz", ".txt", ".md", ".nnue", ".7z")
    hits = [h for h in glob.glob(os.path.join(ROOT, "engines", "**", "stockfish*"), recursive=True)
            if os.path.isfile(h) and not h.lower().endswith(skip)]
    if sys.platform != "win32":  # on Windows only .exe files count; elsewhere the file must be executable
        hits = [h for h in hits if os.access(h, os.X_OK)]
    else:
        hits = [h for h in hits if h.lower().endswith(".exe")]
    if hits:
        return os.path.abspath(sorted(hits)[0])
    found = shutil.which("stockfish")
    if found:
        return found
    for c in ("/usr/games/stockfish", "/usr/local/bin/stockfish", "/opt/homebrew/bin/stockfish", "/usr/bin/stockfish"):
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def win_pct(cp: float) -> float:
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def accuracy(win_best: float, win_move: float) -> float:
    loss = max(0.0, win_best - win_move)
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * loss) - 3.1669))


ELO_LO, ELO_HI = 400, 3500  # selector range: 3500 is about where Stockfish itself tops out


@dataclass(frozen=True)
class Profile:
    """How the bot plays against an opponent of a given rating. Every 100-point step changes all four numbers."""
    elo: int
    aggression: float  # 1.0 = ruthless attacker (400), 0 = pure engine move (>= ~3000)
    min_accuracy: float  # a move must keep this lichess accuracy to be a candidate (92 at 400 -> 99.5 at 3500)
    think: float  # search-time multiplier (1.0 at 400 -> 2.0 at 3500): stronger opponents deserve a deeper search
    multipv: int  # candidate lines considered (5 at 400 -> 2 at 3500)


def profile_for(opp_elo: int) -> Profile:
    e = max(ELO_LO, min(ELO_HI, int(round(opp_elo / 100.0)) * 100))
    u = (e - ELO_LO) / (ELO_HI - ELO_LO)  # 0..1
    return Profile(
        elo=e,
        aggression=round(max(0.0, 1.0 - u ** 0.8 * 1.15), 4),
        min_accuracy=round(92.0 + 7.5 * u ** 0.7, 3),
        think=round(1.0 + 1.0 * u, 3),
        multipv=5 - int(round(3 * u ** 0.8)),
    )


def aggression_for(opp_elo: int) -> float:
    return profile_for(opp_elo).aggression


def _fmt_eval(sc, board) -> str:
    # score from the mover's point of view -> show from White's point of view like chess sites
    if sc.is_mate():
        m = sc.mate()
        return f"Mate in {abs(m)}" if m > 0 else f"Getting mated in {abs(m)}"
    cp = sc.score() if board.turn == chess.WHITE else -sc.score()
    return f"{cp / 100:+.1f}"


def _bonus(board: chess.Board, mv: chess.Move) -> float:
    """Heuristic 'attacking' value of a move (0..~3)."""
    b = 0.0
    victim = board.piece_at(mv.to_square)
    mover = board.piece_at(mv.from_square)
    if board.is_en_passant(mv):
        b += 0.6
    elif victim is not None:
        gain = VALUES[victim.piece_type] - 0.2 * VALUES[mover.piece_type]
        b += 0.7 + 0.15 * gain
    if board.gives_check(mv):
        b += 0.8
    # move pieces toward the enemy king
    ek = board.king(not board.turn)
    if ek is not None and mover is not None and mover.piece_type not in (chess.KING, chess.PAWN):
        d0 = chess.square_distance(mv.from_square, ek)
        d1 = chess.square_distance(mv.to_square, ek)
        b += 0.15 * (d0 - d1)
    if mover is not None and mover.piece_type == chess.PAWN:
        b += 0.1
    if mv.promotion:
        b += 1.0
    return b


class StockfishBrain:
    def __init__(self, path: str | None = None, think_ms: int = 500, threads: int = 3, hash_mb: int = 128):
        self.path = path or find_stockfish()
        self.think_ms = think_ms
        self.engine: chess.engine.SimpleEngine | None = None
        self._threads, self._hash = threads, hash_mb
        self.error = ""
        if self.path:
            self._start()

    def _start(self):
        try:
            kw = {}
            if os.name == "nt":
                kw["creationflags"] = 0x00004000 | 0x08000000  # BELOW_NORMAL priority, no console window
            self.engine = chess.engine.SimpleEngine.popen_uci(self.path, **kw)
            self.engine.configure({"Threads": self._threads, "Hash": self._hash})
            self.engine.analyse(chess.Board(), chess.engine.Limit(time=0.08))  # warm-up: load the network before the first real request
        except Exception as e:  # missing / blocked binary
            self.error = str(e)
            self.engine = None

    @property
    def ready(self) -> bool:
        return self.engine is not None

    def close(self):
        if self.engine is not None:
            try:
                self.engine.quit()
            except Exception:
                pass
            self.engine = None

    def suggest(self, board: chess.Board, opp_elo: int, humanize: float = 1.0, think_ms: int | None = None) -> Suggestion | None:
        if self.engine is None or board.is_game_over():
            return None
        legal = list(board.legal_moves)
        if len(legal) == 1:  # forced: answer instantly
            sg = Suggestion(legal[0], 100.0, legal[0], 1.0, "")
            sg.cands = {legal[0].uci()}
            return sg
        prof = profile_for(opp_elo)
        t = (think_ms or self.think_ms) / 1000.0 * prof.think  # stronger opponent -> deeper search
        try:
            infos = self.engine.analyse(board, chess.engine.Limit(time=t), multipv=min(prof.multipv, len(legal)))
        except Exception:  # engine died / hung / pipe broke: restart it, the caller retries on the next frame
            self.close()
            self._start()
            return None
        lines = []
        for inf in infos:
            pv = inf.get("pv")
            if not pv:
                continue
            sc = inf["score"].pov(board.turn)
            lines.append((pv[0], sc))
        if not lines:
            return None
        best_mv, best_sc = lines[0]
        # forced mate for us: take the shortest one
        mates = [(sc.mate(), mv) for mv, sc in lines if sc.is_mate() and sc.mate() > 0]
        if mates:
            mates.sort(key=lambda t: t[0])
            mv = mates[0][1]
            sg = Suggestion(mv, 100.0, best_mv, 1.0, f"Mate in {mates[0][0]}")
            sg.cands = {mv.uci()}
            return sg

        def wp(sc: chess.engine.PovScore | chess.engine.Score) -> float:
            if sc.is_mate():
                return 100.0 if sc.mate() > 0 else 0.0
            return win_pct(sc.score())

        wb = wp(best_sc)
        cands = []
        for mv, sc in lines:
            acc = accuracy(wb, wp(sc))
            if acc >= prof.min_accuracy:
                cands.append((mv, acc))
        if not cands:
            cands = [(best_mv, 100.0)]
        ag = prof.aggression * humanize
        # when clearly winning, trades/captures are welcome; when worse, stay solid (bonus shrinks)
        scale = ag if wb > 40 else ag * 0.3
        best = max(cands, key=lambda c: c[1] * 0.02 + scale * _bonus(board, c[0]))
        sg = Suggestion(best[0], float(best[1]), best_mv, 1.0, _fmt_eval(best_sc, board))
        sg.cands = {mv.uci() for mv, _ in cands}
        return sg
