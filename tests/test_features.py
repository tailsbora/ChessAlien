import chess
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from alienbot.engine import openings as ob
from tests.render import render


def feed(tr, rd, board, n=3, **kw):
    st = None
    for _ in range(n):
        st = tr.update(rd.read(render(board, **kw)))
    return st


# ---------------------------------------------------------------- piece = position at the start, any artwork
def test_any_artwork_is_learned_from_start_position():
    rd = PieceReader(); tr = Tracker(rd)
    b = chess.Board()
    st = feed(tr, rd, b, shapes=True)
    assert st.board is not None and rd.has_learned()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Bxc6", "dxc6", "O-O", "Bg4"]:
        b.push_san(san)
        st = feed(tr, rd, b, shapes=True)
        assert st.synced and st.board.board_fen() == b.board_fen(), san
    # a brand new tracker joins mid-game: types must come from what was learned at the start
    tr2 = Tracker(rd)
    st2 = feed(tr2, rd, b, n=4, shapes=True, highlight=[chess.C8, chess.G4])
    assert st2.board is not None and st2.board.board_fen() == b.board_fen()


def test_style_library_picks_the_matching_set():
    rd = PieceReader(); tr = Tracker(rd)
    feed(tr, rd, chess.Board(), shapes=True)            # site A: geometric
    tr.reset(); feed(tr, rd, chess.Board())             # site B: normal glyphs (learns a second set)
    assert len(rd.sets) == 2
    b = chess.Board()
    for san in ["d4", "d5", "c4", "e6", "Nc3", "Nf6"]:
        b.push_san(san)
    tr2 = Tracker(rd)
    st = feed(tr2, rd, b, n=4, shapes=True, highlight=[chess.G8, chess.F6])
    assert st.board is not None and st.board.board_fen() == b.board_fen()  # switched back to set A on its own


def test_two_tone_pieces_with_similar_brightness():
    rd = PieceReader(); tr = Tracker(rd)
    kw = dict(wfill=(235, 205, 205), bfill=(160, 140, 140))  # both brighter than the old fixed threshold
    st = feed(tr, rd, chess.Board(), **kw)
    assert st.board is not None and st.my_color == chess.WHITE
    b = chess.Board()
    for san in ["e4", "c5"]:
        b.push_san(san); st = feed(tr, rd, b, **kw)
    assert st.synced and st.board.board_fen() == b.board_fen()


# ---------------------------------------------------------------- lifted / dragged piece must not break tracking
def test_lifted_piece_keeps_position_and_turn():
    rd = PieceReader(); tr = Tracker(rd); b = chess.Board()
    feed(tr, rd, b)
    for san in ["e4", "e5"]:
        b.push_san(san); feed(tr, rd, b)
    fen = tr.board.fen()
    for _ in range(25):  # long drag, nothing dropped
        st = tr.update(rd.read(render(b, lifted=[chess.G1])))
        assert st.board.fen() == fen and st.synced and st.my_turn
    # dragged (off-centre, under the cursor) over a legal square for a long time: still not a move
    for _ in range(12):
        st = tr.update(rd.read(render(b, lifted=[chess.G1], hover=(chess.F3, chess.Piece(chess.KNIGHT, chess.WHITE), 0.3))))
        assert st.board.fen() == fen and st.my_turn
    st = feed(tr, rd, b)  # put back where it was
    assert st.board.fen() == fen and st.synced


def test_drop_is_registered_within_two_frames():
    rd = PieceReader(); tr = Tracker(rd); b = chess.Board()
    feed(tr, rd, b)
    for san in ["e4", "e5"]:
        b.push_san(san); feed(tr, rd, b)
    b.push_san("Nf3")
    st = feed(tr, rd, b, n=2)
    assert st.board.board_fen() == b.board_fen() and not st.my_turn


def test_drop_completes_the_move():
    rd = PieceReader(); tr = Tracker(rd); b = chess.Board()
    feed(tr, rd, b)
    for san in ["e4", "e5"]:
        b.push_san(san); feed(tr, rd, b)
    b.push_san("Nf3")
    st = feed(tr, rd, b)
    assert st.board.board_fen() == b.board_fen() and not st.my_turn


# ---------------------------------------------------------------- opening book
def test_all_openings_parse_and_have_both_sides():
    assert len(ob.OPENINGS) >= 150
    assert len(ob.openings_for(chess.WHITE)) >= 50 and len(ob.openings_for(chess.BLACK)) >= 50
    assert all(o.user_color == chess.WHITE for o in ob.openings_for(chess.WHITE))
    assert all(o.user_color == chess.BLACK for o in ob.openings_for(chess.BLACK))
    names_w = {o.name for o in ob.openings_for(chess.WHITE)}
    assert "Sicilian: Najdorf" not in names_w


def test_book_follows_line_then_stops():
    key = ob.encode(ob.BY_NAME[("Italian Game: Giuoco Piano", "white")])
    b = chess.Board()
    mv, name = ob.book_move(b, key)
    assert b.san(mv) == "e4"
    for san in ["e4", "e5"]:
        b.push_san(san)
    assert b.san(ob.book_move(b, key)[0]) == "Nf3"
    b.push_san("Nf3"); b.push_san("Nc6")
    assert b.san(ob.book_move(b, key)[0]) == "Bc4"
    b = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "c3", "Nf6"]:
        b.push_san(san)
    assert b.san(ob.book_move(b, key)[0]) == "d3"
    b2 = chess.Board()
    for san in ["e4", "d5"]:  # opponent left the line
        b2.push_san(san)
    assert ob.book_move(b2, key) is None


def test_book_for_black_and_transposition():
    key = ob.encode(ob.BY_NAME[("Sicilian: Najdorf", "black")])
    b = chess.Board()
    for san in ["e4"]:
        b.push_san(san)
    assert b.san(ob.book_move(b, key)[0]) == "c5"
    # transposed move order reaches the same position and is still recognised
    for order in (["e4", "c5", "Nf3", "d6", "d4"], ["Nf3", "c5", "e4", "d6", "d4"]):
        b = chess.Board()
        for san in order:
            b.push_san(san)
        assert b.san(ob.book_move(b, key)[0]) == "cxd4", order


# ---------------------------------------------------------------- piece types: consensus + counts, never lose known types
def test_assignment_fixes_one_off_misreads():
    import numpy as np
    from alienbot.capture.pieces import _ORDER
    rd = PieceReader(); tr = Tracker(rd)
    feed(tr, rd, chess.Board(), shapes=True)  # learn the artwork
    cells = rd.read(render(chess.Board(), shapes=True))
    # one-off misreads: the a1 rook looks slightly more like a knight, the b1 knight slightly more like a rook
    for (r, c), (good, bad) in (((7, 0), (chess.ROOK, chess.KNIGHT)), ((7, 1), (chess.KNIGHT, chess.ROOK))):
        cells[r][c].scores[_ORDER.index(good)] = 0.8
        cells[r][c].scores[_ORDER.index(bad)] = 0.9
    for row in cells:
        for x in row:
            x.forced = None
    assert cells[7][0].ptype == chess.KNIGHT  # raw reading is wrong
    rd._assign_types(cells)
    assert cells[7][0].ptype == chess.ROOK and cells[7][1].ptype == chess.KNIGHT
    assert all(cells[7][c].ptype == t for c, t in ((2, chess.BISHOP), (3, chess.QUEEN), (4, chess.KING), (6, chess.KNIGHT), (7, chess.ROOK)))


def test_resync_keeps_known_types_when_image_is_noisy():
    import numpy as np
    rd = PieceReader(); tr = Tracker(rd); b = chess.Board()
    feed(tr, rd, b, shapes=True)
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        b.push_san(san); feed(tr, rd, b, shapes=True)
    tr._known = tr.board.copy(); tr.board = None          # forced resync
    cells = rd.read(render(b, shapes=True))
    for r in range(8):
        for c in range(8):
            cells[r][c].scores = -cells[r][c].scores  # every type reading is now garbage
            cells[r][c].forced = None
    for _ in range(3):
        st = tr.update(cells)
    assert st.board is not None and st.board.board_fen() == b.board_fen()


def test_new_game_as_other_colour_and_no_poisoned_templates():
    rd = PieceReader(); tr = Tracker(rd)
    b = chess.Board()
    st = feed(tr, rd, b, shapes=True)                       # game 1: we are white (bottom)
    assert st.board is not None and not st.flipped
    for san in ["e4", "e5", "Nf3"]:
        b.push_san(san)
        st = feed(tr, rd, b, shapes=True)
    nsets = len(rd.sets)
    # game 2 starts with us as BLACK (board flipped), same tracker object, no reset in between
    st = feed(tr, rd, chess.Board(), n=4, shapes=True, flipped=True)
    assert st.board is not None and st.flipped and st.board.board_fen() == chess.STARTING_BOARD_FEN
    assert st.my_color == chess.BLACK
    # a screen whose colours contradict the claimed orientation must never be memorised
    cells = rd.read(render(chess.Board(), shapes=True, flipped=True))
    assert rd.learn_start(cells, False) is False
    assert rd.learn(cells, chess.Board(), False) == 0
