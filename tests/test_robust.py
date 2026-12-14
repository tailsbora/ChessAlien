import chess
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from tests.render import render

def feed(tr, rd, board, n=3, **kw):
    for _ in range(n):
        st = tr.update(rd.read(render(board, **kw)))
    return st

def test_legal_move_dots_do_not_count_as_pieces():
    rd = PieceReader(); tr = Tracker(); b = chess.Board()
    feed(tr, rd, b)
    st = feed(tr, rd, b, dots=[chess.E3, chess.E4, chess.D3, chess.D4], highlight=[chess.E2])
    assert st.synced and st.board.board_fen() == b.board_fen()
    cells = rd.read(render(b, dots=[chess.E4, chess.E3, chess.A6, chess.C6]))
    assert not cells[4][4].occupied and not cells[5][4].occupied

def test_takeback_is_followed():
    rd = PieceReader(); tr = Tracker(); b = chess.Board()
    feed(tr, rd, b)
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        b.push_san(san); feed(tr, rd, b)
    b.pop(); b.pop()          # user takes back two plies
    st = feed(tr, rd, b)
    assert st.synced and st.board.board_fen() == b.board_fen() and st.my_turn
    b.push_san("Nc3"); st = feed(tr, rd, b)
    assert st.board.board_fen() == b.board_fen()


def test_start_position_memorises_pieces_for_midgame_resync():
    from tests.render import render
    rd = PieceReader()
    tr = Tracker(rd); b = chess.Board()
    feed(tr, rd, b)                       # start position -> all 32 shapes memorised
    assert rd.has_learned()
    b2 = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "c3", "Nf6"]:
        b2.push_san(san)
    last = b2.peek()
    tr2 = Tracker(rd)                     # fresh tracker joining mid-game (e.g. app restarted)
    st = None
    for _ in range(4):
        st = tr2.update(rd.read(render(b2, highlight=[last.from_square, last.to_square])))
    assert st.board is not None and st.board.board_fen() == b2.board_fen()
    assert st.board.turn == chess.WHITE and st.my_turn
