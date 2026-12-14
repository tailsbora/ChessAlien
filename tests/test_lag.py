"""Lag / freeze: several plies appear at once. The tracker must recover with the right piece types and no user action."""
import random

import chess

from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from tests.render import render


def feed(tr, rd, board, flipped=False, n=9, hl=()):
    st = None
    for _ in range(n):
        st = tr.update(rd.read(render(board, flipped=flipped, highlight=hl)))
    return st


def test_jumps_of_many_plies_keep_types():
    rng = random.Random(11)
    for flipped in (False, True):
        rd, tr = PieceReader(), Tracker()
        tr.reader = rd
        b = chess.Board()
        feed(tr, rd, b, flipped)
        for _ in range(12):
            k = rng.choice([1, 2, 5, 6, 7])
            for _ in range(k):
                if not b.is_game_over():
                    b.push(rng.choice(list(b.legal_moves)))
            mv = b.peek()
            st = feed(tr, rd, b, flipped, hl=(mv.from_square, mv.to_square))
            assert st.synced and st.board is not None and st.board.board_fen() == b.board_fen(), (flipped, len(b.move_stack))
            assert st.board.turn == b.turn


def test_history_repair_swapped_pieces():
    """Queen and pawn exchange squares during a lag spike: types follow the pieces, not the squares."""
    rd, tr = PieceReader(), Tracker()
    tr.reader = rd
    b = chess.Board("4k3/3p4/8/8/8/8/8/3QK3 w - - 0 1")
    feed(tr, rd, b)
    for san in ["Qd5", "Kf8", "Qxd7"]:
        b.push_san(san)
    st = feed(tr, rd, b, hl=(chess.D5, chess.D7))
    assert st.board is not None and st.board.board_fen() == b.board_fen()


def test_recovers_after_blank_frames():
    rd, tr = PieceReader(), Tracker()
    tr.reader = rd
    b = chess.Board()
    feed(tr, rd, b)
    b.push_san("e4")
    st = feed(tr, rd, b)
    import numpy as np

    grey = np.full((360, 360, 3), 200, np.uint8)
    for _ in range(10):
        tr.update(rd.read(grey))
    b.push_san("e5")
    st = feed(tr, rd, b, n=8)
    assert st.board is not None and st.board.board_fen() == b.board_fen() and st.synced
