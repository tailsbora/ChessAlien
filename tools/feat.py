import numpy as np, chess
from PIL import Image
from alienbot.capture.board_detect import find_board
from alienbot.capture.pieces import PieceReader, square_of, _ncc
im = np.array(Image.open("tests/fixtures/chesscom_full_screen.png").convert("RGB")) if False else np.array(Image.open("tests/fixtures/chesscom_gray_e4e5.png").convert("RGB"))
r = find_board(im, down=2); crop = im[r.y:r.y+r.size, r.x:r.x+r.size]
rd = PieceReader("alienbot/capture/default_templates.npz"); cells = rd.read(crop)
b = chess.Board(); b.push_san("e4"); b.push_san("e5")
feats = {}
for rr in range(8):
    for cc in range(8):
        c = cells[rr][cc]
        if not c.occupied: continue
        p = b.piece_at(square_of(rr, cc, False)); m = c.mask > 0.5
        rows = np.where(m.any(1))[0]; cols = np.where(m.any(0))[0]
        h = (rows[-1]-rows[0]+1)/24; w = (cols[-1]-cols[0]+1)/24
        feats.setdefault(p.piece_type, []).append((h, w, float(c.mask.mean()), _ncc(c.mask, c.mask[:, ::-1]), c.mask.mean()/(h*w), (rows[0]+rows[-1])/48))
for t, v in sorted(feats.items()):
    a = np.array(v).mean(0); print(t, "h %.2f w %.2f area %.2f sym %.2f fill %.2f cy %.2f" % tuple(a))
