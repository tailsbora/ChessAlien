import os, sys, time, tempfile
os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="ab_live_")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PySide6.QtCore import QCoreApplication, QTimer
import alienbot.service as svc
from alienbot.config import Settings
dur = int(sys.argv[1]) if len(sys.argv) > 1 else 15
app = QCoreApplication(sys.argv)
S = Settings(); S.region = []; S.last_region = []
w = svc.CaptureWorker(S, lambda: ({}, None))
T0 = time.time()
w.stateChanged.connect(lambda d: print(round(time.time() - T0, 1), d.get("status"), (d.get("fen") or "")[:45], d.get("flipped"), (d.get("sugg") or ["", "", "", ""])[3], flush=True))
w.message.connect(lambda m: print("MSG", m, flush=True))
w.set_scanning(True); w.start()
QTimer.singleShot(dur * 1000, app.quit); app.exec(); w.stop(); w.wait(3000)
