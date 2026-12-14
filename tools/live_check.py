import numpy as np
from alienbot.capture.screen import Grabber
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
g = Grabber(); im = g.grab(1); print(im.shape)
r = find_board(im, down=3); print(r)
if r:
    rd = PieceReader("alienbot/capture/default_templates.npz"); tr = Tracker(rd)
    cells = rd.read(im[r.y:r.y+r.size, r.x:r.x+r.size])
    for _ in range(3): st = tr.update(cells)
    print(st.board.fen() if st.board else None, st.synced, st.turn_known, st.my_turn)
