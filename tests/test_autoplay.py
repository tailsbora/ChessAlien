import chess
from alienbot.autoplay import play_move, square_center


class Rec:
    def __init__(self): self.p = (0, 0); self.clicks = []
    def pos(self): return self.p
    def move(self, x, y): self.p = (x, y)
    def down(self): self.clicks.append(self.p)
    def up(self): pass
    def esc_down(self): return False


def test_square_centres_match_board_orientation():
    reg = (100, 50, 800)
    assert square_center(reg, False, chess.A1) == (150, 800)   # a1 bottom-left for White
    assert square_center(reg, False, chess.H8) == (850, 100)
    assert square_center(reg, True, chess.A1) == (850, 100)    # flipped board: a1 top-right
    assert square_center(reg, True, chess.H8) == (150, 800)


def test_clicks_start_then_end_and_promotion():
    reg = (100, 50, 800)
    for flipped in (False, True):
        m = Rec()
        assert play_move(m, reg, flipped, chess.E2, chess.E4, sleep=lambda s: None) == "ok"
        assert len(m.clicks) == 2
        for (x, y), sq in zip(m.clicks, (chess.E2, chess.E4)):
            cx, cy = square_center(reg, flipped, sq)
            assert abs(x - cx) <= 0.18 * 100 + 1 and abs(y - cy) <= 0.18 * 100 + 1
        m = Rec()
        play_move(m, reg, flipped, chess.A7, chess.A8, promotion=True, sleep=lambda s: None)
        assert len(m.clicks) == 3
