import itertools, time, numpy as np, chess, cv2
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from tests.render import render
themes = {"green": ((238,238,210),(118,150,86)), "brown": ((240,217,181),(181,136,99)), "blue": ((222,227,230),(140,162,173)),
          "gray": ((200,205,208),(100,90,86)), "purple": ((240,240,240),(125,135,150)), "dark": ((120,120,120),(70,70,70))}
rng = np.random.default_rng(1)
bad = []
for (name,(lt,dk)), size, flipped in itertools.product(themes.items(), (360, 504, 720, 904), (False, True)):
    scr = rng.integers(20, 60, (1080, 1920, 3), dtype=np.uint8)
    scr[:, :300] = (32, 33, 36)
    x0, y0 = int(rng.integers(320, 900)), int(rng.integers(30, 1000 - size))
    b = chess.Board()
    scr[y0:y0+size, x0:x0+size] = render(b, size, flipped=flipped, light=lt, dark=dk)
    r = find_board(scr, down=3)
    ok_det = r is not None and abs(r.x-x0)<=6 and abs(r.y-y0)<=6 and abs(r.size-size)<=10
    st = None
    if r:
        rd = PieceReader(); tr = Tracker(rd)
        cells = rd.read(scr[r.y:r.y+r.size, r.x:r.x+r.size])
        for _ in range(3): st = tr.update(cells)
    ok_read = st is not None and st.board is not None and st.board.board_fen()==chess.STARTING_BOARD_FEN and st.flipped==flipped and st.synced
    if not (ok_det and ok_read): bad.append((name,size,flipped,ok_det, ok_read, r))
print("failures:", len(bad), "of", len(themes)*4*2)
for x in bad: print(x)
