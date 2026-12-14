"""Turns the worker's stream of state messages into finished games.

Pure Python (no Qt): `Recorder.feed(state, now)` is called for every state message. A game starts when the start position
shows up (or, when the app is launched mid-game, with whatever position it first sees), every later position is explained
by up to 3 legal plies, and the game is saved when it ends on the board (mate / stalemate / draw), when a new game
starts, or when the board has been gone for a while (resignation, flag fall, tab closed).
"""
from __future__ import annotations

import chess

from .store import GameRecord, new_id

RESUME_WINDOW_S = 30 * 60  # a game that was cut off this recently can be continued instead of starting a new record
RESUME_PLIES = 8
MIN_PLIES = 4  # shorter "games" (aborted / misread) are not worth keeping
IDLE_END_S = 45.0  # board gone for this long -> the game is over
CONFIRM = 2  # a position that cannot be explained must repeat this often before the game is cut


def explain(prev: chess.Board, target_fen: str, max_plies: int = 3) -> list[chess.Move] | None:
    """Legal moves that lead from `prev` to a position whose piece placement and side to move equal `target_fen`.

    Only moves that touch a square where the two positions differ (or one touched earlier in the line) are tried, so even
    a 6-8 ply jump (page froze, app restarted mid-game) is found in a blink."""
    parts = target_fen.split()
    want_board, want_turn = parts[0], (parts[1] == "w") if len(parts) > 1 else None

    def ok(b: chess.Board) -> bool:
        return b.board_fen() == want_board and (want_turn is None or b.turn == want_turn)

    if ok(prev):
        return []
    tgt = chess.Board(None)
    tgt.set_board_fen(want_board)
    diff = 0
    for sq in chess.SQUARES:
        if prev.piece_at(sq) != tgt.piece_at(sq):
            diff |= 1 << sq
    tmap = tgt.piece_map()
    ctx = {"budget": 60000}  # hard cap on positions examined: an unexplainable screen must never stall the UI
    b = prev.copy()
    for depth in range(1, max_plies + 1):
        res = _search(b, ok, depth, [], diff, 0, tmap, ctx)
        if res is not None:
            return res
        if ctx["budget"] <= 0:
            return None
    return None


def _mismatch(b: chess.Board, tmap: dict) -> int:
    pm = b.piece_map()
    n = sum(1 for sq, p in pm.items() if tmap.get(sq) != p)
    return n + sum(1 for sq in tmap if sq not in pm)


def _search(b: chess.Board, ok, depth: int, path: list, diff: int, touched: int, tmap: dict, ctx: dict):
    for mv in list(b.legal_moves):
        m = (1 << mv.from_square) | (1 << mv.to_square)
        if not (m & (diff | touched)):
            continue
        ctx["budget"] -= 1
        if ctx["budget"] <= 0:
            return None
        b.push(mv)
        if depth == 1:
            hit = ok(b)
            b.pop()
            if hit:
                return path + [mv]
            continue
        # every ply changes at most 4 squares (castling): hopeless lines are cut early
        if _mismatch(b, tmap) > 4 * (depth - 1):
            b.pop()
            continue
        res = _search(b, ok, depth - 1, path + [mv], diff, touched | m, tmap, ctx)
        b.pop()
        if res is not None:
            return res
    return None


class Recorder:
    def __init__(self, on_saved=None, on_started=None, last_game=None):
        self.last_game = last_game or (lambda: None)  # () -> newest saved GameRecord (or None)
        self.on_saved = on_saved or (lambda rec: None)
        self.on_started = on_started or (lambda rec: None)
        self.rec: GameRecord | None = None
        self.board: chess.Board | None = None
        self._bad = 0
        self._bad_fen = None
        self._last_seen = 0.0

    @property
    def active(self) -> bool:
        return self.rec is not None

    # ------------------------------------------------------------------ input
    def feed(self, st: dict, now: float):
        fen = st.get("fen")
        status = st.get("status")
        if not fen or status in ("idle", "searching"):
            self.tick(now)
            return
        self._last_seen = now
        try:
            cur = chess.Board(fen)
        except ValueError:
            return
        if not cur.king(chess.WHITE) or not cur.king(chess.BLACK):
            return
        mine = st.get("my_color")
        if self.rec is None:
            self._begin(cur, mine, now)
            return
        if mine is not None and self.rec.my_color is None:
            self.rec.my_color = bool(mine)
        # a fresh start position while we hold a longer game = new game
        if cur.board_fen() == chess.STARTING_BOARD_FEN and len(self.rec.moves) >= 1 and cur.turn == chess.WHITE:
            self._finish(now)
            self._begin(cur, mine, now)
            return
        path = explain(self.board, fen)
        if path is None:
            if fen == self._bad_fen:
                self._bad += 1
            else:
                self._bad_fen, self._bad = fen, 1
            if self._bad >= CONFIRM:  # the screen really shows something else: a different game / big jump
                self._finish(now)
                self._begin(cur, mine, now)
            return
        self._bad, self._bad_fen = 0, None
        for mv in path:
            self.rec.moves.append(mv.uci())
            self.board.push(mv)
        if path and self.board.is_game_over(claim_draw=False):
            self.rec.result = self.board.result(claim_draw=False)
            self._finish(now)

    def tick(self, now: float):
        """Call regularly: ends a game when the board has been gone for a while."""
        if self.rec is not None and self._last_seen and now - self._last_seen > IDLE_END_S:
            self._finish(now)

    def flush(self, now: float):
        """App is closing."""
        if self.rec is not None:
            self._finish(now)

    # ------------------------------------------------------------------ internals
    def _begin(self, cur: chess.Board, mine, now: float):
        if cur.is_game_over():
            return
        if cur.board_fen() != chess.STARTING_BOARD_FEN and self._resume(cur, mine, now):
            return
        self.board = cur.copy()
        self.rec = GameRecord(id=new_id(now), started=now, start_fen=cur.fen(), my_color=None if mine is None else bool(mine))
        self._bad, self._bad_fen = 0, None
        self.on_started(self.rec)

    def _resume(self, cur: chess.Board, mine, now: float) -> bool:
        """The app was restarted / lost the board mid-game: if this position follows on from the newest unfinished game,
        continue that game instead of creating a second, half-empty record."""
        prev = self.last_game()
        if prev is None or prev.result != "*" or now - (prev.ended or prev.started) > RESUME_WINDOW_S:
            return False
        if mine is not None and prev.my_color is not None and bool(mine) != prev.my_color:
            return False
        try:
            b = chess.Board(prev.start_fen)
            for u in prev.moves:
                b.push_uci(u)
        except ValueError:
            return False
        path = explain(b, cur.fen(), RESUME_PLIES)
        if path is None:
            return False
        for mv in path:
            prev.moves.append(mv.uci())
            b.push(mv)
        prev.analysis = None  # the game got longer: it has to be analysed again
        prev.ended = 0.0
        self.rec, self.board = prev, b
        self._bad, self._bad_fen = 0, None
        self.on_started(prev)
        return True

    def _finish(self, now: float):
        rec, self.rec, self.board = self.rec, None, None
        if rec is None:
            return
        rec.ended = now
        if len(rec.moves) >= MIN_PLIES:
            if rec.result == "*":
                b = chess.Board(rec.start_fen)
                for u in rec.moves:
                    b.push(chess.Move.from_uci(u))
                if b.is_game_over():
                    rec.result = b.result()
            rec.save()
            self.on_saved(rec)
