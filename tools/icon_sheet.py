import os, sys
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
app = QGuiApplication(sys.argv)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from alienbot.ui import icons
names = ["play","capture","brush","gear","info","close","minimize","expand","fullscreen","restore","palette","eye","hide","check","next","prev"]
img = QImage(1100, 520, QImage.Format_ARGB32); img.fill(QColor("#0c120e"))
p = QPainter(img)
# big logo
icons.draw_logo(p, QRectF(20, 10, 300, 300), "#a8ffc2", "#1d6e38", width=2.6, glow=0.0)
icons.draw_logo(p, QRectF(330, 30, 96, 96), "#a8ffc2", "#1d6e38", width=3.0)
icons.draw_logo(p, QRectF(330, 140, 44, 44), "#a8ffc2", "#1d6e38", width=3.4)
icons.draw_logo(p, QRectF(390, 140, 30, 30), "#a8ffc2", "#1d6e38", width=3.8)
for i, n in enumerate(names):
    x, y = 460 + (i % 8) * 80, 20 + (i // 8) * 100
    icons.paint(p, n, QRectF(x, y, 56, 56), "#47c872")
    icons.paint(p, n, QRectF(x + 8, y + 62, 24, 24), "#47c872")
p.end()
img.save(os.path.join(os.path.dirname(__file__), "..", "data", "icon_sheet.png"))
