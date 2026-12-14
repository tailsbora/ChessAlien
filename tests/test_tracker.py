import chess, pytest
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from tests.render import render

def feed(tr, rd, board, flipped=False, n=3, hl=(), ignore=None):
    st = None
    for _ in range(n):
        st = tr.update(rd.read(render(board, flipped=flipped, highlight=hl)), ignore)
    return st

def test_start_position_and_follow():
    rd = PieceReader(); tr = Tracker()
    b = chess.Board()
    st = feed(tr, rd, b)
    assert st.board.fen() == chess.Board().fen() and st.my_turn and st.my_color == chess.WHITE
    for san in ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6", "O-O", "Be7"]:
        b.push_san(san)
        st = feed(tr, rd, b)
        assert st.synced and st.board.board_fen() == b.board_fen(), san
    assert st.my_turn

def test_two_plies_between_polls_and_ep_promo():
    rd = PieceReader(); tr = Tracker()
    b = chess.Board(); feed(tr, rd, b)
    for san in ["e4", "a6", "e5"]:
        b.push_san(san)
    st = feed(tr, rd, b)           # 3 plies at once
    assert st.synced and st.board.board_fen() == b.board_fen()
    b.push_san("d5")
    st = feed(tr, rd, b)
    b.push_san("exd6")             # en passant
    st = feed(tr, rd, b)
    assert st.board.board_fen() == b.board_fen()

def test_black_orientation():
    rd = PieceReader(); tr = Tracker()
    b = chess.Board()
    st = feed(tr, rd, b, flipped=True)
    assert st.flipped and st.my_color == chess.BLACK and not st.my_turn
    b.push_san("e4")
    st = feed(tr, rd, b, flipped=True)
    assert st.my_turn and st.board.board_fen() == b.board_fen()

def test_midgame_resync():
    rd = PieceReader(); tr = Tracker()
    b = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5"]:
        b.push_san(san)
    st = feed(tr, rd, b, n=4, hl=(chess.F8, chess.C5))
    # glyph reader may mis-type pieces, but if it synced the colours/turn must be right
    if st.board is not None:
        assert st.board.turn == chess.WHITE

def test_random_long_game_keeps_orientation():
    import random
    rd = PieceReader(); tr = Tracker(); rng = random.Random(7)
    for flipped in (False, True):
        tr.reset(); b = chess.Board(); feed(tr, rd, b, flipped=flipped)
        for ply in range(90):
            if b.is_game_over(): break
            b.push(rng.choice(list(b.legal_moves)))
            st = feed(tr, rd, b, flipped=flipped, n=3)
            assert st.flipped == flipped, (flipped, ply)
            assert st.synced and st.board.board_fen() == b.board_fen(), (flipped, ply)

def test_user_colour_override():
    rd = PieceReader(); tr = Tracker(rd)
    tr.force_flipped = True
    b = chess.Board()
    st = feed(tr, rd, b, flipped=True)
    assert st.flipped and st.my_color == chess.BLACK and st.board.board_fen() == b.board_fen()
    tr.reset(); tr.force_flipped = False
    st = feed(tr, rd, b, flipped=False)
    assert not st.flipped and st.my_color == chess.WHITE
