import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
import os, sys, time
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from alienbot.app import load_fonts
from PySide6.QtGui import QFont
app.setFont(QFont(load_fonts(), 10))
from alienbot.ui.main_window import MainWindow
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
def pump(ms):
    end = time.time() + ms / 1000
    while time.time() < end: app.processEvents(); time.sleep(0.01)
w = MainWindow(app); w.show(); pump(1800); w.worker.set_scanning(False)
for i, n in enumerate(["play", "capture", "custom", "settings", "about"]):
    w.select_tab(i); pump(700); w.grab().save(os.path.join(OUT, f"ui_{n}.png"))
w.select_tab(0); w.resize(1500, 860); pump(500); w.grab().save(os.path.join(OUT, "ui_big.png"))
w.pill.move(60, 60); w.pill.setWindowOpacity(1.0); w.pill.show(); pump(200); w.pill.grab().save(os.path.join(OUT, "ui_pill.png"))
w.worker.stop(); w.worker.wait(2000); w.tray.hide(); w.pill.hide()
