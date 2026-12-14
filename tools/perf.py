import time, numpy as np, cv2
from PIL import Image
from alienbot.capture.pieces import PieceReader, CELL
im = np.array(Image.open("tests/fixtures/chesscom_gray_e4e5.png").convert("RGB"))
rd = PieceReader("alienbot/capture/default_templates.npz")
img = cv2.resize(im,(512,512),interpolation=cv2.INTER_AREA)
t=time.time()
for _ in range(10): rd.read(img)
print("read ms:", (time.time()-t)*100)
