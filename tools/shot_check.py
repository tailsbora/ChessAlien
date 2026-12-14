import sys, cv2, numpy as np, chess
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader, CELL
from alienbot.capture.tracker import Tracker
def load(p):
    return cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB)
def cells_of(im, rd, box=None):
    if box is None:
        r = find_board(im, down=1); print("board", r)
        box = (r.x, r.y, r.size)
    x, y, s = box
    return rd.read(im[y:y+s, x:x+s]), box
if __name__ == "__main__":
    rd = PieceReader(None); tr = Tracker(rd)
    for p in sys.argv[1:]:
        im = load(p)
        cells, box = cells_of(im, rd)
        for _ in range(3): st = tr.update(cells)
        print(p[-20:], st.board.fen() if st.board else None, "flipped", st.flipped, "synced", st.synced, "turn_known", st.turn_known, "my_turn", st.my_turn)
        for r in range(8):
            print(" ".join(("." if not c.occupied else ("W" if c.white else "b")+(chess.piece_symbol(c.ptype) if c.ptype else "?")) .ljust(3) for c in cells[r]), "   lum", [int(c.lum) if c.occupied else 0 for c in cells[r]])
