import sys, time, numpy as np
from alienbot.capture.screen import Grabber
from alienbot.capture.board_detect import find_board
g = Grabber(); im = g.grab(1); r = find_board(im, down=3)
dur = float(sys.argv[1]); out = open(sys.argv[2], "w")
prev = None; t0 = time.time()
while time.time() - t0 < dur:
    f = g.grab(1, (r.x, r.y, r.size, r.size))
    s = f[::8, ::8].astype(np.int16)
    if prev is not None:
        d = float(np.abs(s - prev).mean())
        if d > 0.3:
            out.write(f"{time.time():.2f}\tchange {d:.1f}\n"); out.flush()
    prev = s
    time.sleep(0.05)
