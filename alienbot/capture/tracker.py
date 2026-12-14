"""Turn per-frame board readings into a trustworthy game state.

Strategy: piece *colours + occupancy* are read reliably from the image, piece *types* less so. So once a position is
known we follow the game by finding the legal move sequence that explains each change in occupancy (types come from
the move history, never from the image). Types from the image are only used to (re)synchronise mid-game.
"""
from __future__ import annotations

from dataclasses import dataclass

import chess
import numpy as np

from .pieces import Cell, square_of

START = chess.Board()
START_SIG = (int(START.occupied), int(START.occupied_co[chess.WHITE]))
STABLE_FRAMES = 2
OWN_FRAMES = 2  # our own move must stay on screen one frame longer (a piece being dragged over a square is not a move)
RESYNC_FRAMES = 4
MAX_DEPTH = 3


FULL = (1 << 64) - 1


def sig_of(board: chess.Board, m: int = FULL) -> tuple[int, int]:
    """Occupancy + white-piece bitboards; `m` masks out squares we cannot read (our own overlay badge)."""
    return int(board.occupied) & m, int(board.occupied_co[chess.WHITE]) & m


def rec_limited(b: chess.Board, obs, diff: int, limit: int, m: int = FULL, loose: bool = False, collect: list | None = None):
    """All legal move sequences of exactly `limit` plies that explain `obs` (only moves touching a differing square).
    loose=True: the colour read on squares the sequence itself touched is not trusted (a piece sitting on a highlighted
    or badge-covered square can be misjudged) - occupancy must still match exactly."""

    def go(path, touched):
        for mv in list(b.legal_moves):
            bf, bt = 1 << mv.from_square, 1 << mv.to_square
            if not ((bf | bt) & (diff | touched)):
                continue
            b.push(mv)
            if len(path) + 1 == limit:
                o, w = sig_of(b, m)
                t = touched | bf | bt
                hit = o == obs[0] and ((w ^ obs[1]) & (~t if loose else FULL) & o) == 0
                b.pop()
                if hit:
                    if collect is None:
                        return path + [mv]
                    collect.append(path + [mv])
                    if len(collect) >= 24:
                        return collect[0]
                continue
            res = go(path + [mv], touched | bf | bt)
            b.pop()
            if res is not None:
                return res
            if collect is not None and len(collect) >= 24:
                return collect[0]
        return None

    return go([], 0)


@dataclass
class TrackState:
    board: chess.Board | None
    my_color: bool  # chess.WHITE if the user is at the bottom as white
    flipped: bool
    synced: bool  # board matches what is on screen right now
    turn_known: bool
    my_turn: bool
    new_move: bool = False
    holding: bool = False  # a piece of ours is lifted / being dragged: the position itself has not changed

    @property
    def ready(self) -> bool:
        return self.board is not None and self.synced and self.turn_known and self.my_turn


class Tracker:
    def __init__(self, reader=None):
        self.reader = reader  # optional PieceReader, used to self-learn templates
        self.board: chess.Board | None = None
        self.turn_known = False
        self.flipped = False
        self.force_flipped: bool | None = None  # user override of the board orientation (None = auto-detect)
        self._pending = None
        self._count = 0
        self._miss = 0
        self.synced = False
        self._learned_for: tuple | None = None
        self.holding = False
        self._known: chess.Board | None = None  # last trusted board (types from move tracking)
        self._noise = 0
        self._rest: dict = {}
        self._nopath = None
        self._m = FULL
        self.dbg = ""
        self._known_trusted = False
        self._trusted = False  # board history starts from a seen start position (types are certain)

    # ------------------------------------------------------------------ helpers
    def reset(self):
        self.board = None
        self.turn_known = False
        self.synced = False
        self._known = None
        self._rest = {}
        self._pending, self._count, self._miss = None, 0, 0

    def _orient(self, cells) -> bool:
        if self.force_flipped is not None:
            return self.force_flipped
        score = 0
        for r in range(8):
            for c in range(8):
                x = cells[r][c]
                if x.occupied:
                    w = 4 if x.ptype == chess.KING else 1  # a king stays near its own back rank: strong evidence
                    score += w * (1 if x.white else -1) * (1 if r >= 4 else -1)
        if score > 0:
            return False
        if score < 0:
            return True
        return self.flipped

    @staticmethod
    def _observe(cells, flipped, ignore, board) -> tuple[int, int]:
        """Occupancy / colour bitboards seen on screen. Squares in `ignore` (our own overlay badge) read as blank here
        and are masked out of every comparison (see Tracker._m)."""
        occ = white = 0
        for r in range(8):
            for c in range(8):
                sq = square_of(r, c, flipped)
                if sq in ignore:
                    continue
                x = cells[r][c]
                if x.occupied:
                    occ |= 1 << sq
                    if x.white:
                        white |= 1 << sq

        return occ, white

    def _find_path(self, obs, max_depth=MAX_DEPTH, cells=None, flipped=False, loose_ok=True):
        """Shortest legal move sequence from self.board reaching occupancy/colour signature obs.
        Only moves that touch a square that differs on screen (or a square an earlier move of the path touched) can be
        part of the shortest explanation, which keeps this fast even for hopeless frames."""
        b = self.board
        assert b is not None
        target_occ, target_white = obs
        if bin(target_occ).count("1") > bin(b.occupied).count("1"):
            return None
        key = (b.fen(), obs, b.turn)
        if self._nopath == key:
            return None
        cur = sig_of(b, self._m)
        diff = (cur[0] ^ target_occ) | ((cur[1] ^ target_white) & cur[0] & target_occ)
        if diff == 0 or bin(diff).count("1") > 4 * max_depth:
            self._nopath = key
            return None

        # iterative deepening: the shortest explanation wins
        for loose in (False, True):
            if loose and not loose_ok:
                break
            if loose and self._in_hand(obs):
                return None  # a lifted / dragged piece looks exactly like a capture whose colours were misread: wait for the drop
            for d in range(1, max_depth + 1):
                if cells is not None:
                    allp: list = []
                    rec_limited(b, obs, diff, d, self._m, loose, allp)
                    if allp:  # several legal explanations of the same occupancy: the silhouettes pick the real one
                        return max(allp, key=lambda pth: self._path_score(pth, cells, flipped))
                    continue
                res = rec_limited(b, obs, diff, d, self._m, loose)
                if res is not None:
                    return res
        self._nopath = key
        return None

    def _path_score(self, path, cells, flipped) -> float:
        from .pieces import _ORDER

        b = self.board.copy()
        before = b.piece_map()
        for mv in path:
            b.push(mv)
        tot = 0.0
        for r in range(8):
            for c in range(8):
                sq = square_of(r, c, flipped)
                pc = b.piece_at(sq)
                if pc is not None and before.get(sq) != pc and cells[r][c].occupied:
                    tot += float(cells[r][c].scores[_ORDER.index(pc.piece_type)])
        return tot - 0.001 * len(path)

    def _find_path_stray(self, obs, flipped):
        """Like _find_path, but allows ONE extra piece of ours on a square that was empty (the piece we are dragging)."""
        b = self.board
        mine = chess.BLACK if flipped else chess.WHITE
        cur_o, cur_w = sig_of(b, self._m)
        occ, white = obs
        mine_bits = (occ & ~white) if mine == chess.BLACK else (occ & white)
        cand = mine_bits & ~cur_o
        if bin(cand).count("1") != 1:
            return None
        o2 = (occ & ~cand, white & ~cand)
        p = self._find_path(o2)
        if p is None or any(b.color_at(m_.from_square) == mine for m_ in p[:1]) and len(p) == 1 and b.turn == mine:
            return None
        return p

    def _in_hand(self, obs) -> bool:
        """One piece of the side to move is lifted (selected / being dragged): screen = position minus that piece,
        plus at most one stray piece under the cursor."""
        b = self.board
        if b is None:
            return False
        bo, bw = sig_of(b, self._m)
        oo, ow = obs
        removed = bo & ~oo
        added = oo & ~bo
        if bin(removed).count("1") != 1 or bin(added).count("1") > 1:
            return False
        sq = removed.bit_length() - 1
        pc = b.piece_at(sq)
        if pc is None or pc.color != b.turn:
            return False
        common = bo & oo
        mismatch = (bw ^ ow) & common
        return bin(mismatch).count("1") <= 1

    def _dropped(self, cells, mv: chess.Move, flipped: bool) -> bool:
        """The moved piece sits where a resting piece of its kind sits (dropped), not off-centre under the cursor
        (dragged). The reference is that same kind of piece at rest on this very board, so asymmetric pieces (knights)
        and any artwork work. Unknown reference -> assume dropped."""
        if not (self._m >> mv.to_square) & 1:
            return True  # destination is under our own badge: cannot be judged, and the origin square already emptied
        pc = self.board.piece_at(mv.from_square) if self.board is not None else None
        ref = self._rest.get((bool(pc.color), pc.piece_type)) if pc is not None else None
        if ref is None:
            return True
        for r in range(8):
            for c in range(8):
                if square_of(r, c, flipped) == mv.to_square:
                    x = cells[r][c]
                    if not x.occupied:
                        return True
                    return abs(x.cx - ref) < 0.04
        return True

    def _remember_rest(self, cells, flipped):
        """Where (horizontally) each kind of piece rests inside its square on this board - from exactly matched frames."""
        if self.board is None:
            return
        acc: dict = {}
        for r in range(8):
            for c in range(8):
                x = cells[r][c]
                if not x.occupied:
                    continue
                p = self.board.piece_at(square_of(r, c, flipped))
                if p is not None:
                    acc.setdefault((bool(p.color), p.piece_type), []).append(x.cx)
        for k, v in acc.items():
            self._rest[k] = float(np.median(v))

    def _close(self, obs) -> bool:
        b = self.board
        if b is None:
            return False
        bo, bw = sig_of(b, self._m)
        oo, ow = obs
        diff = (bo ^ oo) | ((bw ^ ow) & bo & oo)
        return 0 < bin(diff).count("1") <= 2

    def _takeback(self, obs) -> bool:
        """Position equals an earlier one in the move stack (undo / takeback): pop back to it."""
        b = self.board
        if b is None or not b.move_stack:
            return False
        popped = []
        for _ in range(min(6, len(b.move_stack))):
            popped.append(b.pop())
            if sig_of(b, self._m) == obs:
                return True
        for mv in reversed(popped):
            b.push(mv)
        return False

    def _highlighted(self, cells) -> list[tuple[int, int]]:
        """Cells whose background deviates from the checker colours (last-move tint)."""
        by_par = {0: [], 1: []}
        for r in range(8):
            for c in range(8):
                by_par[(r + c) % 2].append(cells[r][c].bg)
        med = {k: np.median(np.array(v), axis=0) for k, v in by_par.items()}
        out = []
        for r in range(8):
            for c in range(8):
                if np.linalg.norm(np.array(cells[r][c].bg) - med[(r + c) % 2]) > 22:
                    out.append((r, c))
        return out

    def _build_from_cells(self, cells, flipped, ignore=frozenset(), old=None) -> chess.Board | None:
        b = chess.Board(None)
        for r in range(8):
            for c in range(8):
                x = cells[r][c]
                sq = square_of(r, c, flipped)
                if sq in ignore and old is not None:  # under our own badge: the text covers the piece, trust the history
                    op = old.piece_at(sq)
                    if op is not None:
                        b.set_piece_at(sq, op)
                    continue
                if x.occupied and x.ptype is not None:
                    b.set_piece_at(sq, chess.Piece(x.ptype, bool(x.white)))
        if len(b.pieces(chess.KING, chess.WHITE)) != 1 or len(b.pieces(chess.KING, chess.BLACK)) != 1:
            return None
        # castling rights guess from home squares
        rights = 0
        if b.piece_at(chess.E1) == chess.Piece(chess.KING, chess.WHITE):
            if b.piece_at(chess.H1) == chess.Piece(chess.ROOK, chess.WHITE):
                rights |= chess.BB_H1
            if b.piece_at(chess.A1) == chess.Piece(chess.ROOK, chess.WHITE):
                rights |= chess.BB_A1
        if b.piece_at(chess.E8) == chess.Piece(chess.KING, chess.BLACK):
            if b.piece_at(chess.H8) == chess.Piece(chess.ROOK, chess.BLACK):
                rights |= chess.BB_H8
            if b.piece_at(chess.A8) == chess.Piece(chess.ROOK, chess.BLACK):
                rights |= chess.BB_A8
        b.castling_rights = rights
        return b

    def _from_history(self, cells, flipped, old: chess.Board) -> chess.Board | None:
        """Rebuild the position after an arbitrary jump (lag, freeze, many plies at once) WITHOUT trusting the image for
        piece types: pieces that stayed put keep their known type; the pieces that moved (the multiset of types that left
        their squares) are re-assigned to the new squares of that colour by silhouette score (optimal assignment).
        Pawns cannot land on the back ranks, promotions may only appear there, a king stays a king."""
        from scipy.optimize import linear_sum_assignment

        from .pieces import _ORDER

        b = chess.Board(None)
        for colour in (chess.WHITE, chess.BLACK):
            seen: dict[int, Cell] = {}
            for r in range(8):
                for c in range(8):
                    x = cells[r][c]
                    if x.occupied and bool(x.white) == colour:
                        seen[square_of(r, c, flipped)] = x
            kept = {sq: old.piece_at(sq).piece_type for sq in seen if old.piece_at(sq) is not None and old.piece_at(sq).color == colour}
            # a square where the image clearly disagrees with the old type may hold a DIFFERENT piece that moved in (two
            # pieces swapping places over several plies): free it, the multiset assignment below sorts it out
            for sq in [q for q, pt in kept.items() if seen[q].ptype is not None and seen[q].ptype != pt]:
                del kept[sq]
            free_sq = [sq for sq in seen if sq not in kept]
            gone = [p.piece_type for sq, p in old.piece_map().items() if p.color == colour and sq not in kept]
            for sq, pt in kept.items():
                b.set_piece_at(sq, chess.Piece(pt, colour))
            if not free_sq:
                continue
            if len(free_sq) > len(gone):
                return None
            last = 7 if colour == chess.WHITE else 0
            cols = [(pt, False) for pt in gone] + [(pt, True) for pt in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT) if chess.PAWN in gone]
            cost = np.full((len(free_sq), len(cols)), 9.0)
            for i, sq in enumerate(free_sq):
                sc = seen[sq].scores
                rank = chess.square_rank(sq)
                for j, (pt, promo) in enumerate(cols):
                    if pt == chess.PAWN and rank in (0, 7):
                        continue
                    if promo and rank != last:
                        continue
                    cost[i, j] = -float(sc[_ORDER.index(pt)]) + (0.15 if promo else 0.0) - (1.5 if pt == chess.KING else 0.0)
            ri, ci = linear_sum_assignment(cost)
            if any(cost[i, j] >= 9.0 for i, j in zip(ri, ci)):
                return None
            for i, j in zip(ri, ci):
                b.set_piece_at(free_sq[i], chess.Piece(cols[j][0], colour))
        if len(b.pieces(chess.KING, chess.WHITE)) != 1 or len(b.pieces(chess.KING, chess.BLACK)) != 1:
            return None
        rights = 0
        for sq in chess.scan_forward(old.castling_rights):
            k = chess.E1 if sq < 8 else chess.E8
            colr = chess.WHITE if sq < 8 else chess.BLACK
            if b.piece_at(k) == chess.Piece(chess.KING, colr) and b.piece_at(sq) == chess.Piece(chess.ROOK, colr):
                rights |= 1 << sq
        b.castling_rights = rights
        return b

    def _resync(self, cells, flipped, ignore=frozenset()):
        # 1. exactly the starting position?
        obs = self._observe(cells, flipped, set(), None)
        if obs == START_SIG:
            self.board = chess.Board()
            self._known = None
            self._trusted = True
            self.turn_known = True
            self._learn_start(cells, flipped)
            return True
        if self.reader is not None:
            self.reader.rescore(cells)  # choose the remembered piece style that fits this screen
        b = self._build_from_cells(cells, flipped, ignore, self._known)
        if b is None:
            return False
        # side to move from last-move highlight
        hl = self._highlighted(cells)
        movers = {bool(cells[r][c].white) for r, c in hl if cells[r][c].occupied}
        turn = None
        if len(movers) == 1:
            turn = not movers.pop()
        elif len(movers) == 2:  # a piece of ours is selected (highlighted) on top of the opponent's last move
            turn = chess.BLACK if flipped else chess.WHITE
        old = self._known
        cand = [b]
        hist_used = False
        if old is not None and not ignore:
            try:
                hb = self._from_history(cells, flipped, old)
            except Exception:
                hb = None
            if hb is not None:
                cand.insert(0, hb)
                hist_used = True
        if old is not None and bin(old.occupied ^ int(b.occupied)).count("1") <= 8:
            # same game, a few moves later: never let a noisy frame override types we already know from the move history
            m = b.copy()
            for sq, pc in list(m.piece_map().items()):
                op = old.piece_at(sq)
                if op is not None and op.color == pc.color and op.piece_type != pc.piece_type:
                    m.set_piece_at(sq, op)
            cand.insert(1 if hist_used else 0, m)
        for cb in cand:
            cb.turn = turn if turn is not None else chess.WHITE
            if not cb.is_valid():  # opponent king can't be in check while it is our move
                cb.turn = not cb.turn
                if not cb.is_valid():
                    continue
            b = cb
            break
        else:
            return False
        self.board = b
        self._trusted = bool(hist_used and b is cand[0] and self._known_trusted)
        self.turn_known = turn is not None
        return True

    # ------------------------------------------------------------------ main entry
    def update(self, cells: list[list[Cell]], ignore: set[int] | None = None) -> TrackState:
        ignore = ignore or set()
        # Orientation is locked while a game is being followed (a piece-colour majority is NOT stable mid-game);
        # it is only re-estimated when there is no tracked position (start / resync).
        flipped = self.flipped if self.board is not None else self._orient(cells)
        self.flipped = flipped
        self._m = FULL
        for q in ignore:
            self._m &= ~(1 << q)
        obs = self._observe(cells, flipped, ignore, self.board)
        if obs == self._pending:
            self._count += 1
        else:
            self._pending, self._count = obs, 1
        new_move = False
        if self._count >= STABLE_FRAMES:
            if self.board is None:
                if self._resync(cells, flipped, ignore):
                    self.synced = True
            elif sig_of(self.board, self._m) == obs:
                self._noise = 0
                self.holding = False
                self.synced = True
                self._miss = 0
                self._remember_rest(cells, flipped)
                self._learn(cells)
            else:
                self.holding = False
                path = self._find_path(obs, cells=cells, flipped=flipped)
                if path is None and not self.turn_known:
                    self.board.turn = not self.board.turn
                    path = self._find_path(obs, cells=cells, flipped=flipped, loose_ok=False)
                    if path is None:
                        self.board.turn = not self.board.turn
                if path is None and self.turn_known:  # side to move was guessed wrong (highlight misread): try the other side
                    self.board.turn = not self.board.turn
                    path = self._find_path(obs, cells=cells, flipped=flipped, loose_ok=False)
                    if path is not None:
                        self.turn_known = False
                    else:
                        self.board.turn = not self.board.turn
                stray = False
                if path is None:  # opponent moved while one of our pieces is being dragged (an extra piece under the cursor)
                    path, stray = self._find_path_stray(obs, flipped), True
                my_color_now = chess.BLACK if flipped else chess.WHITE
                if (
                    path
                    and self.board.turn == my_color_now
                    and self.turn_known
                    and (self._count < OWN_FRAMES or (self._count < 40 and not self._dropped(cells, path[0], flipped)))
                ):
                    # looks like our own move, but give a dragged piece time to actually be dropped
                    self.holding = True
                    self.synced = True
                elif path and stray:
                    for mv in path:
                        self.board.push(mv)
                    self.turn_known = True
                    self.synced = True
                    self.holding = True
                    self._miss = 0
                    self._noise = 0
                    new_move = True
                elif path:
                    for mv in path:
                        self.board.push(mv)
                    self.turn_known = True
                    self.synced = True
                    self._miss = 0
                    self._noise = 0
                    new_move = True
                    self._learn(cells)
                elif self._takeback(obs):
                    self.synced = True
                    self._miss = 0
                    new_move = True
                elif self.force_flipped is None and self._observe(cells, not flipped, ignore, None) == START_SIG:
                    # a new game started and we are on the other side of the board than in the previous one
                    flipped = not flipped
                    self.flipped = flipped
                    self.board = chess.Board()
                    self.turn_known = True
                    self.synced = True
                    new_move = True
                    self._known = None
                    self._trusted = True
                    self._learn_start(cells, flipped)
                elif obs == (START_SIG[0] & self._m, START_SIG[1] & self._m):
                    self.board = chess.Board()
                    self._trusted = True
                    self.turn_known = True
                    self.synced = True
                    new_move = True
                    self._learn_start(cells, flipped)
                elif self._in_hand(obs):
                    self.holding = True
                    self.synced = True
                    self._miss = 0
                elif self._close(obs) and self._noise < 60:
                    # one or two squares misread (hint rings, arrows, animations): ignore, don't throw the game away
                    self._noise += 1
                    self.holding = True
                    self.synced = True
                else:
                    self.synced = False
                    self._miss += 1
                    if self._miss == 1:
                        bo, bw = sig_of(self.board, self._m)
                        self.dbg = f"miss fen={self.board.fen()} add={chess.SquareSet(obs[0] & ~bo)} rem={chess.SquareSet(bo & ~obs[0])} colour={chess.SquareSet((bw ^ obs[1]) & bo & obs[0])} mask={self._m != FULL}"
                    if self._miss >= RESYNC_FRAMES:
                        self._miss = 0
                        self._known = self.board.copy() if self.board is not None else self._known
                        self._known_trusted = self._trusted
                        self.board = None
                        flipped = self._orient(cells)  # the colours may now be on the other side (new game as the other colour)
                        self.flipped = flipped
                        if self._resync(cells, flipped, ignore):
                            self.synced = True
        my_color = chess.BLACK if flipped else chess.WHITE
        my_turn = bool(self.board is not None and self.board.turn == my_color)
        return TrackState(self.board.copy() if self.board else None, my_color, flipped, self.synced and self.board is not None, self.turn_known, my_turn, new_move, self.holding)

    def _learn_start(self, cells, flipped):
        if self.reader is not None:
            self.reader.learn_start(cells, flipped)
            self._learned_for = (chess.STARTING_BOARD_FEN, flipped)

    def _learn(self, cells):
        """Self-supervised template learning: types come from the tracked board, shapes from the image."""
        if self.reader is None or self.board is None or not self._trusted:
            return
        key = (self.board.board_fen(), self.flipped)
        if key == self._learned_for:
            return
        self._learned_for = key
        # only learn from cleanly matching positions, and not every frame
        if self.board.fullmove_number % 3 == 1 or not self.reader.has_learned():
            self.reader.learn(cells, self.board, self.flipped)
