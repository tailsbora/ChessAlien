import os, sys, chess
sys.path.insert(0, "tools")
from shot_check import load, cells_of
from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
D = os.environ.get("ALIENBOT_FRAMES", "frames/blob-")
ids = sys.argv[1:]
rd = PieceReader(None); tr = Tracker(rd); box = None
for i in ids:
    im = load(D + i + ".jpg")
    cells, box = cells_of(im, rd, box)
    for _ in range(3): st = tr.update(cells)
    print(i, st.board.fen() if st.board else None, "flip", st.flipped, "sync", st.synced, "turnk", st.turn_known, "myturn", st.my_turn, "hold", st.holding)
    types = "".join((chess.piece_symbol(c.ptype).upper() if c.white else chess.piece_symbol(c.ptype)) if c.occupied and c.ptype else ("?" if c.occupied else ".") for row in cells for c in row)
    print("   raw", types)
