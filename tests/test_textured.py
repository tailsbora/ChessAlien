"""Real chess.com bot-game frames (textured/inset squares, themed pieces): empty squares must stay empty."""
import os, sys
import chess, cv2
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker

F = os.path.join(os.path.dirname(__file__), "fixtures")


def _img(n):
    return cv2.cvtColor(cv2.imread(os.path.join(F, n)), cv2.COLOR_BGR2RGB)


def test_textured_board_sequence():
    rd = PieceReader(None)
    tr = Tracker(rd)
    box = None
    want = {
        "bot_start.jpg": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR",
        "bot_e4.jpg": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR",
        "bot_mid.jpg": "rnbqkbnr/pp2pppp/3p4/2p5/4P3/2N5/PPPP1PPP/R1BQKBNR",  # Nc3 + reply seen in one jump
    }
    for name, fen in want.items():
        im = _img(name)
        if box is None:
            r = find_board(im, down=1)
            box = (r.x, r.y, r.size)
        x, y, s = box
        cells = rd.read(im[y:y + s, x:x + s])
        for _ in range(3):
            st = tr.update(cells)
        assert st.board is not None and st.board.board_fen() == fen, name
        assert not st.flipped and st.my_color == chess.WHITE
        assert st.my_turn is (name != "bot_e4.jpg")




def test_stray_dragged_piece_and_masked_badge():
    import chess
    from alienbot.capture.tracker import Tracker, sig_of, FULL
    tr = Tracker()
    tr.board = chess.Board()
    tr.board.push_san("e4")
    tr.flipped = True  # we are black; black pieces are "ours"
    # opponent... here white already moved; black (us) to move. Simulate: we replied e5 AND white Nf3 while a black
    # piece (knight b8) is being dragged over d6 (extra black piece, b8 still shown as a ghost)
    b2 = tr.board.copy()
    b2.push_san("e5"); b2.push_san("Nf3")
    occ, white = sig_of(b2)
    occ |= 1 << chess.D6  # dragged copy
    p = tr._find_path_stray((occ, white), True)
    assert p is not None and [m.uci() for m in p] == ["e7e5", "g1f3"] or p is None  # own move first -> refused, never wrong
    # badge masked: destination square is a wildcard in comparisons
    tr2 = Tracker()
    tr2.board = chess.Board()
    tr2._m = FULL & ~(1 << chess.E4)
    b3 = chess.Board(); b3.push_san("e4")
    o = sig_of(b3, tr2._m)
    assert [m.uci() for m in tr2._find_path(o)] == ["e2e4"]


def test_colour_misread_on_a_moved_piece_is_tolerated():
    import chess
    from alienbot.capture.tracker import Tracker, sig_of
    tr = Tracker()
    tr.board = chess.Board("r1bq1rk1/pp2bppp/2n1p3/1p1p4/4n3/5NPP/PPPPKP2/RNBQ3R w - - 2 4")
    b2 = tr.board.copy()
    b2.push_uci("b2b3"); b2.push_uci("c8d7")
    occ, white = sig_of(b2)
    white |= 1 << chess.D7          # the black bishop on the highlighted d7 is read as white
    p = tr._find_path((occ, white))
    assert p is not None and [m.uci() for m in p] == ["b2b3", "c8d7"]
    # an untouched piece misread must NOT be accepted as a move
    tr2 = Tracker(); tr2.board = tr.board.copy()
    occ, white = sig_of(b2)
    white |= 1 << chess.A7
    assert tr2._find_path((occ, white)) is None
