import os, sys, time, tempfile
os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="ab_e2e_")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cv2, numpy as np
from PySide6.QtCore import QCoreApplication, QTimer
import alienbot.service as svc
from alienbot.config import Settings
D = os.environ.get("ALIENBOT_FRAMES", "frames/blob-")
ids = ["1797073777031-t0wm2k", "1797073830076-ne3h8o", "1797073835587-2s7bri", "1797073844549-6vhsy6", "1797076236981-js469l", "1797076244199-8mq5sw"]
frames = [cv2.cvtColor(cv2.imread(D + i + ".jpg"), cv2.COLOR_BGR2RGB) for i in ids]
# (seconds from start, frame index)
sched = [(0, 0), (4, 3), (9, 5)]
T0 = time.time()
def cur():
    t = time.time() - T0; k = 0
    for s, f in sched:
        if t >= s: k = f
    return k
class Fake:
    def monitors(self): return [{"left": 0, "top": 0, "width": 800, "height": 600}, {"left": 0, "top": 0, "width": 800, "height": 600}]
    def grab(self, mi=1, region=None):
        f = frames[cur()]
        if region is None: return f.copy()
        x, y, w, h = region
        return f[max(0, y):y + h, max(0, x):x + w].copy()
    def close(self): pass
svc.Grabber = Fake
app = QCoreApplication(sys.argv)
S = Settings(); S.region = []; S.last_region = []
w = svc.CaptureWorker(S, lambda: ({}, None))
log = []
def on(d):
    log.append((round(time.time() - T0, 2), cur(), d.get("status"), d.get("fen", "")[:40] if d.get("fen") else None, d.get("sugg") and d["sugg"][3]))
    print(log[-1], flush=True)
w.stateChanged.connect(on)
w.set_scanning(True)
w.start()
QTimer.singleShot(22000, app.quit)
app.exec()
w.stop(); w.wait(3000)
