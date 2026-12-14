import sys, os, numpy as np, chess
from PIL import Image
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader
sym = {1:'p',2:'n',3:'b',4:'r',5:'q',6:'k'}
def show(name, rd, crop):
    cells = rd.read(crop)
    print("==", name, "sets", len(rd.sets), "learned", rd.has_learned())
    for rr in range(8):
        print(''.join((' . ' if not c.occupied else ' '+(sym[c.ptype].upper() if c.white else sym[c.ptype])+' ') for c in cells[rr]))
im = np.array(Image.open("tests/fixtures/chesscom_gray_e4e5.png").convert("RGB"))
r = find_board(im, down=2); crop = im[r.y:r.y+r.size, r.x:r.x+r.size]
show("glyph only", PieceReader(), crop)
show("default templates", PieceReader("alienbot/capture/default_templates.npz"), crop)
show("user templates", PieceReader(os.path.join(os.environ["APPDATA"], "AlienBot", "templates.npz")), crop)
