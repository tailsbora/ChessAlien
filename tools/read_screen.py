import sys, time, numpy as np, chess
from PIL import Image
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader, square_of
from alienbot.capture.tracker import Tracker
im = np.array(Image.open(sys.argv[1]).convert("RGB")); print(im.shape)
t=time.time(); r = find_board(im, down=3); print(r, round(time.time()-t,1),"s")
crop = im[r.y:r.y+r.size, r.x:r.x+r.size]
rd = PieceReader("alienbot/capture/default_templates.npz")
cells = rd.read(crop)
sym = {1:'p',2:'n',3:'b',4:'r',5:'q',6:'k'}
for rr in range(8):
    print(''.join((' . ' if not c.occupied else ' '+(sym[c.ptype].upper() if c.white else sym[c.ptype])+' ') for c in cells[rr]))
tr = Tracker(rd)
for _ in range(3): st = tr.update(cells)
print(st.board.fen() if st.board else None, st.synced, st.turn_known, st.my_turn)
