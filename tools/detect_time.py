import time, numpy as np
from PIL import Image
from alienbot.capture.board_detect import find_board
im = np.array(Image.open("tests/fixtures/chesscom_full_screen.png").convert("RGB"))
for down in (3, 4):
    t=time.time(); r=find_board(im, down=down); print(down, r, round(time.time()-t,2))
