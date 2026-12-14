import numpy as np
from PIL import Image
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker

def test_chesscom_vs_bot_screenshot():
    im = np.array(Image.open("tests/fixtures/chesscom_full_screen.png").convert("RGB"))
    r = find_board(im, down=3)
    assert abs(r.x - 228) <= 4 and abs(r.y - 187) <= 4 and abs(r.size - 824) <= 8
    rd = PieceReader("alienbot/capture/default_templates.npz"); tr = Tracker()
    cells = rd.read(im[r.y:r.y + r.size, r.x:r.x + r.size])
    for _ in range(3): st = tr.update(cells)
    assert st.board.board_fen() == "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR"
    assert st.my_turn and st.my_color
