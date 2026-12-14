"""Keep ALL of Chess Alien's own windows - including the move overlay - out of screen captures and recordings.

Otherwise the mini board in the corner pill (a perfect chess board!) or the preview in the main window can be
detected as "the" board, and screen recordings / streams would show the suggested move. Because the overlay is then
invisible to our own capture as well, the tracker sees the clean board. Only if Windows refuses the exclusion (very old
builds) does the overlay report `capture_hidden == False` and the worker falls back to un-blending its tint.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QWidget

WDA_EXCLUDEFROMCAPTURE = 0x11
ENABLED = True  # Settings -> "Hide from screenshots and screen sharing"


def exclude(widget: QWidget) -> bool:
    """Hide `widget` from captures (or, when the setting is off, make it visible again). True = it IS hidden now."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        ok = bool(ctypes.windll.user32.SetWindowDisplayAffinity(int(widget.winId()), WDA_EXCLUDEFROMCAPTURE if ENABLED else 0))
        return ok and ENABLED
    except Exception:
        return False


def set_enabled(on: bool):
    """Apply the setting to every window that exists right now (new windows follow it when they are shown)."""
    global ENABLED
    ENABLED = bool(on)
    from PySide6.QtWidgets import QApplication

    for w in QApplication.topLevelWidgets():
        if w.isVisible():
            w.capture_hidden = exclude(w)


class Guard(QObject):
    """App-wide filter: every top-level window is hidden from capture when it is shown."""

    def __init__(self, keep: tuple = ()):
        super().__init__()
        self.keep = keep

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow() and not isinstance(obj, self.keep):
            obj.capture_hidden = exclude(obj)
        return False
