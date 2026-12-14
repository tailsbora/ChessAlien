import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
"""Render every page (and the compact pill) to PNGs in data/ for visual checks."""
import os, sys
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv); app.setFont(QFont("Segoe UI", 10))
from alienbot.ui.main_window import MainWindow

OUT = os.path.join(os.path.dirname(__file__), "..", "data")
w = MainWindow(app); w.show(); app.processEvents()
for i, name in enumerate(["play", "capture", "custom", "settings", "about"]):
    w.select_tab(i); app.processEvents()
    w.grab().save(os.path.join(OUT, f"shot_{name}.png"))
w.set_scheme("chesscom"); w.select_tab(0); app.processEvents(); w.grab().save(os.path.join(OUT, "shot_play_chesscom.png"))
w.set_scheme("alien")
w.pill.resize(252, 52); w.pill.setWindowOpacity(1.0); w.pill.show(); app.processEvents()
w.pill.grab().save(os.path.join(OUT, "shot_pill.png"))
w.worker.stop(); w.worker.wait(2000)
print("ok")
