import os as _os, tempfile as _tf
_os.environ['ALIENBOT_HOME'] = _tf.mkdtemp(prefix='alienbot_test_')
import os, sys
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from alienbot.app import load_fonts
from PySide6.QtGui import QFont
fam = load_fonts(); app.setFont(QFont(fam, 10)); print("font", fam)
from alienbot.ui.main_window import MainWindow
from alienbot.ui.overlay import Overlay
import chess
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
w = MainWindow(app); w.S.ask_opponent = False; w.show(); app.processEvents()
w.worker.set_scanning(False)
b = chess.Board(); [b.push_san(m) for m in ("e4", "e5")]
st = {"status": "mymove", "fen": b.fen(), "board": b.board_fen(), "flipped": False, "my_color": True, "sugg": (chess.G1, chess.F3, 100.0, "g1f3", "+0.3"), "book": "Italian Game: Giuoco Piano"}
w.pill.set_state(st); w.pill.move(100, 60); w.pill.setWindowOpacity(1.0); w.pill.show(); app.processEvents()
w.pill.grab().save(os.path.join(OUT, "shot_pill.png"))
w.pill.opening.popup.open_at(w.pill.opening, True, "auto"); app.processEvents()
w.pill.opening.popup.grab().save(os.path.join(OUT, "shot_popup_white.png"))
w.pill.opening.popup.search.setText("sici"); app.processEvents()
w.pill.opening.popup.grab().save(os.path.join(OUT, "shot_popup_search.png"))
w.pill.opening.popup.open_at(w.pill.opening, False, "auto"); w.pill.opening.popup.search.setText("sici"); app.processEvents()
print("black list:", [w.pill.opening.popup.list.item(i).text() for i in range(min(6, w.pill.opening.popup.list.count()))])
print("white list:", )
w.pill.opening.popup.open_at(w.pill.opening, True, "auto"); w.pill.opening.popup.search.setText("sici"); app.processEvents()
print([w.pill.opening.popup.list.item(i).text() for i in range(min(6, w.pill.opening.popup.list.count()))])
w.play.set_state(st); app.processEvents(); w.grab().save(os.path.join(OUT, "shot_play3.png"))
# overlay tile
ov = Overlay(w.S); ov.resize(480, 480); ov.show_move(chess.G1, chess.F3, 100.0, False)
from PySide6.QtGui import QPixmap, QColor
pm = QPixmap(480, 480); pm.fill(QColor("#eeeed2")); ov.render(pm); pm.save(os.path.join(OUT, "shot_overlay.png"))
w.worker.stop(); w.worker.wait(2000); w.tray.hide(); w.pill.hide(); ov.hide()
