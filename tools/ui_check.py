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
w = MainWindow(app); w.show(); pump(1500); w.worker.set_scanning(False)
assert not hasattr(w.settings_page, "engine_seg")
w.toggle_fullscreen(); pump(600)
print("fullscreen:", w.isFullScreen(), w.btn_full.icon_name); w.grab().save(os.path.join(OUT, "ui_full.png"))
w.toggle_fullscreen(); pump(300); print("restored:", not w.isFullScreen(), w.btn_full.icon_name, w.size().width())
w.toggle_fullscreen(); pump(200); w.collapse(); pump(1200); print("collapse from fullscreen -> pill visible:", w.pill.isVisible(), "fs:", w.isFullScreen())
w.pill.grab().save(os.path.join(OUT, "ui_pill.png")); w.expand(); pump(900)
w.T.set("snow"); w.select_tab(4); pump(1500); w.grab().save(os.path.join(OUT, "ui_snow_about.png"))
from alienbot.config import Settings
S = Settings.load(); print("engine forced:", S.engine)
w.worker.stop(); w.worker.wait(2000); w.tray.hide(); w.pill.hide()
