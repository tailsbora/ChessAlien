import os, sys
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPen
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
app = QGuiApplication(sys.argv)
from alienbot.ui import icons
N = 1024  # drawn big, then downsampled by PIL for every .ico size
img = QImage(N, N, QImage.Format_ARGB32); img.fill(Qt.transparent)
p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
bg = QLinearGradient(0, 0, 0, N); bg.setColorAt(0, QColor("#0f1a13")); bg.setColorAt(1, QColor("#070b08"))
p.setPen(Qt.NoPen); p.setBrush(bg); p.drawRoundedRect(QRectF(30, 30, N - 60, N - 60), 230, 230)
ring = QLinearGradient(0, 0, 0, N); ring.setColorAt(0, QColor("#47c872")); ring.setColorAt(1, QColor("#1d5e33"))
p.setPen(QPen(ring, 10)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(36, 36, N - 72, N - 72), 224, 224)
icons.draw_logo(p, QRectF(150, 140, 724, 724), "#b6ffcb", "#1d8a46", width=2.6, glow=0.5)
p.end()
out = os.path.join(os.path.dirname(__file__), "..", "assets")
img.save(os.path.join(out, "alienbot_big.png"))
im = Image.open(os.path.join(out, "alienbot_big.png"))
im.resize((256, 256), Image.LANCZOS).save(os.path.join(out, "alienbot.png"))
im.save(os.path.join(out, "alienbot.ico"), sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
os.remove(os.path.join(out, "alienbot_big.png"))
print("icon ok")
