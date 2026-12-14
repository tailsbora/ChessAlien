import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
import os, sys, mss
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
app = QApplication(sys.argv); app.setFont(QFont("Segoe UI", 10))
from alienbot.ui.main_window import MainWindow
w = MainWindow(app); w.show()
log = []
def crop_top_right(name):
    with mss.MSS() as s:
        m = s.monitors[1]
        im = s.grab({"left": m["left"] + m["width"] - 420, "top": m["top"], "width": 420, "height": 120})
        Image.frombytes("RGB", im.size, im.bgra, "raw", "BGRX").save(os.path.join(os.path.dirname(__file__), "..", "data", name))
QTimer.singleShot(800, w.collapse)
QTimer.singleShot(1000, lambda: log.append(("mid", w.ghost.geometry().getRect(), round(w.ghost.windowOpacity(), 2))))
QTimer.singleShot(2200, lambda: (crop_top_right("pill_corner.png"), log.append(("pill", w.pill.isVisible(), w.pill.geometry().getRect(), w.isVisible()))))
QTimer.singleShot(2600, w.expand)
QTimer.singleShot(4000, lambda: (log.append(("expanded", w.isVisible(), w.pill.isVisible(), w.geometry().getRect())), print(log), w.quit()))
sys.exit(app.exec())
