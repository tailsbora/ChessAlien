"""Is the move overlay invisible to screen capture? (mss uses the same path as most recorders' display capture)"""
import os, sys, tempfile, time
os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="ab_ov_")
import numpy as np
from PySide6.QtWidgets import QApplication
from alienbot.config import Settings
from alienbot.ui.overlay import Overlay
from alienbot.capture.screen import Grabber
app = QApplication(sys.argv)
S = Settings(); S.overlay_alpha = 0.9
ov = Overlay(S)
x, y, size = 300, 200, 400
ov.set_region(x, y, size)
g = Grabber()
def snap():
    for _ in range(15):
        app.processEvents(); time.sleep(0.03)
    return g.grab(1, (x, y, size, size)).astype(int)
base = snap()
noise = np.abs(snap() - base).mean()
print('background noise: %.3f' % noise)
ov.show_move(12, 28, 97.0, False)
shown = snap()
print("overlay visible:", ov.isVisible(), "capture_hidden flag:", ov.capture_hidden)
d = np.abs(shown - base).mean()
print("mean pixel change in capture with overlay on: %.3f" % d)
print("PASS (invisible to capture)" if d < 1.0 and ov.capture_hidden else "FAIL (overlay is captured)")
ov.clear()
# control: with the exclusion removed the overlay MUST show up (proves the test can fail)
import ctypes
ov2 = Overlay(S); ov2.set_region(x, y, size); ov2.show_move(12, 28, 97.0, False)
ctypes.windll.user32.SetWindowDisplayAffinity(int(ov2.winId()), 0)
d2 = np.abs(snap() - base).mean()
print("control (exclusion removed) change: %.3f" % d2, "-> test is meaningful" if d2 > 3 else "-> TEST INVALID")
g.close()
