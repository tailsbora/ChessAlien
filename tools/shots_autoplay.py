import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
import os, sys
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from alienbot.app import load_fonts
from PySide6.QtGui import QFont
app.setFont(QFont(load_fonts(), 10))
from alienbot.ui.main_window import MainWindow
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
w = MainWindow(app); w.show(); app.processEvents(); w.worker.set_scanning(False)
w.pill.move(100, 60); w.pill.setWindowOpacity(1.0); w.pill.show(); app.processEvents()
w.pill.ap.setChecked(True); app.processEvents()
print("pill->main sync:", w.S.autoplay, w.play.ap.isChecked())
w.play.ap_ov.setChecked(True); app.processEvents()
w.play.ap.setChecked(False); app.processEvents()
print("main->pill sync:", w.S.autoplay, w.pill.ap.isChecked(), "overlay setting", w.S.autoplay_overlay)
w.play.ap_ov.setChecked(False); w.play.ap.setChecked(True); app.processEvents()
import time; time.sleep(0.4); app.processEvents()
w.grab().save(os.path.join(OUT, "shot_play_autoplay.png")); w.pill.grab().save(os.path.join(OUT, "shot_pill_autoplay.png"))
w.S.autoplay = False; w.worker.stop(); w.worker.wait(2000); w.tray.hide(); w.pill.hide()
