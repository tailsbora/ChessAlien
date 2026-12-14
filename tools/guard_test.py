import os, sys, tempfile
os.environ['ALIENBOT_HOME'] = tempfile.mkdtemp(prefix='ab_')
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
import chess
app = QApplication(sys.argv)
from alienbot.app import load_fonts
app.setFont(QFont(load_fonts(), 10))
from alienbot.ui.capture_guard import Guard
from alienbot.ui.overlay import Overlay
g = Guard(keep=(Overlay,)); app.installEventFilter(g)
from alienbot.ui.main_window import MainWindow
w = MainWindow(app); w.S.ask_opponent = False; w.worker.set_scanning(False)
b = chess.Board()
w.pill.set_state({"status":"opponent","fen":b.fen(),"board":b.board_fen(),"flipped":False,"my_color":True,"sugg":None})
w.pill.move(1500, 60); w.pill.setWindowOpacity(1.0); w.pill.show(); w.show()
for _ in range(10): app.processEvents()
import time; time.sleep(0.5); app.processEvents()
from alienbot.capture.screen import Grabber
from alienbot.capture.board_detect import find_board
im = Grabber().grab(1)
print("detected with pill+window visible:", find_board(im, down=3))
from PIL import Image
Image.fromarray(im[40:340, 1480:1780]).save(os.path.join(os.path.dirname(__file__), "..", "data", "guard.png"))
w.worker.stop(); w.worker.wait(2000); w.tray.hide()
