import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
import os, sys
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); app.setFont(QFont("Segoe UI", 10))
from alienbot.ui.main_window import MainWindow
import chess
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
w = MainWindow(app); w.S.ask_opponent = False; w.show(); app.processEvents()
b = chess.Board(); [b.push_san(m) for m in ("e4", "e5")]
w.worker.set_scanning(False)
w.play.set_state({"status": "mymove", "fen": b.fen(), "flipped": False, "sugg": (chess.G1, chess.F3, 98.0, "g1f3", "+0.3")})
app.processEvents(); w.grab().save(os.path.join(OUT, "shot_play2.png"))
w.select_tab(2); app.processEvents(); w.grab().save(os.path.join(OUT, "shot_custom2.png"))
w.select_tab(3); app.processEvents(); w.grab().save(os.path.join(OUT, "shot_settings2.png"))
w.worker.stop(); w.worker.wait(2000); w.tray.hide()
