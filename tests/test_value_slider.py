import os
import tempfile

os.environ.setdefault("ALIENBOT_HOME", tempfile.mkdtemp(prefix="alienbot_test_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alienbot import theme as th
from alienbot.ui.widgets import EloSlider, ValueSlider

app = QApplication.instance() or QApplication([])


def _theme():
    return th.ThemeManager()


def test_value_slider_typing_snaps_and_clamps():
    T = _theme()
    got = []
    v = ValueSlider(T, 50, 1000, 70, step=10, suffix=" ms")
    v.valueChanged.connect(got.append)
    assert v.value() == 70 and v.edit.text() == "70"
    v.edit.setText("123")
    v.edit.committed.emit(123.0)
    assert v.value() == 120 and got[-1] == 120.0
    v.edit.committed.emit(99999.0)
    assert v.value() == 1000
    v.edit.committed.emit(float("nan"))
    assert v.edit.text() == "1000"


def test_float_slider_and_elo_typing():
    T = _theme()
    f = ValueSlider(T, 0.25, 4.0, 1.5, step=0.05, suffix="x", decimals=2)
    assert f.value() == 1.5 and f.edit.text() == "1.50"
    e = EloSlider(T, 1200)
    e.num.committed.emit(1840.0)
    assert e.value() == 1800
    e.num.committed.emit(10.0)
    assert e.value() == 400
