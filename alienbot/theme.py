"""Colour schemes and the Qt stylesheet built from them."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor


@dataclass(frozen=True)
class Scheme:
    key: str
    name: str
    bg: str  # window background
    panel: str  # sidebar / title bar
    card: str  # cards
    card2: str  # raised elements
    border: str
    text: str
    muted: str
    accent: str  # primary action
    accent_dark: str  # 3D bottom edge
    accent_hi: str
    danger: str = "#e5484d"
    on_accent: str = "#ffffff"
    light: str = "#ebecd0"  # board preview squares
    dark: str = "#739552"


SCHEMES: dict[str, Scheme] = {
    s.key: s
    for s in [
        Scheme("alien", "Alien", "#070b08", "#0c120e", "#111a14", "#18251c", "#1f3025", "#e9f2ec", "#7f9a8a", "#2f8f4e", "#1d5e33", "#47c872", light="#cfe3d3", dark="#2f6b46"),
        Scheme("chesscom", "Chess.com", "#211f1c", "#262421", "#2f2d2a", "#3a3835", "#44413d", "#f1f1ee", "#a09d98", "#81b64c", "#4f7a28", "#a3d160", light="#ebecd0", dark="#739552"),
        Scheme("midnight", "Midnight", "#080b12", "#0d121c", "#121927", "#1a2336", "#26324a", "#e8eef9", "#8393ad", "#3b7ddd", "#23508f", "#6aa3f5", light="#dfe6f1", dark="#5b7aa6"),
        Scheme("ember", "Ember", "#0e0907", "#150d0a", "#1d120e", "#2a1b15", "#3a251c", "#f6ece6", "#a58b7e", "#d9622b", "#8f3d14", "#ff8a4d", light="#f0d9b5", dark="#b58863"),
        Scheme("violet", "Violet", "#0a0710", "#100b19", "#171024", "#21173a", "#30244f", "#efe9fb", "#9788b5", "#8a5cf0", "#5a35b0", "#b08dff", light="#e6dcf7", dark="#8470b5"),
        Scheme("snow", "Snow", "#eceee9", "#ffffff", "#ffffff", "#f1f3ee", "#d9ddd4", "#1c241f", "#6a766e", "#3f8f45", "#2a6430", "#58b560", light="#ebecd0", dark="#739552"),
    ]
}
ORDER = list(SCHEMES)


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, key: str = "alien"):
        super().__init__()
        self.key = key if key in SCHEMES else "alien"

    @property
    def s(self) -> Scheme:
        return SCHEMES[self.key]

    def set(self, key: str):
        if key in SCHEMES and key != self.key:
            self.key = key
            self.changed.emit()

    def cycle(self):
        i = (ORDER.index(self.key) + 1) % len(ORDER)
        self.set(ORDER[i])

    def c(self, name: str) -> QColor:
        return QColor(getattr(self.s, name))


def qss(s: Scheme) -> str:
    return f"""
* {{ font-family: "Lexend", "Segoe UI", "Helvetica Neue", "Noto Sans", "Arial"; font-weight: 400; color: {s.text}; outline: 0; }}
QToolTip {{ background: {s.card2}; color: {s.text}; border: 1px solid {s.border}; border-radius: 8px; padding: 6px 8px; }}
QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 26px; font-weight: 500; }}
QLabel#h2 {{ font-size: 17px; font-weight: 500; }}
QLabel#muted {{ color: {s.muted}; font-size: 13px; }}
QLabel#big {{ font-size: 34px; font-weight: 500; }}
QFrame#card {{ background: {s.card}; border: 1px solid {s.border}; border-radius: 16px; }}
QFrame#card2 {{ background: {s.card2}; border: 1px solid {s.border}; border-radius: 12px; }}
QPushButton {{
    background: {s.card2}; border: 1px solid {s.border}; border-bottom: 3px solid {s.border};
    border-radius: 14px; padding: 9px 18px; font-size: 14px; font-weight: 500;
}}
QPushButton:hover {{ background: {s.border}; }}
QPushButton:pressed {{ border-bottom-width: 1px; padding-top: 11px; }}
QPushButton:disabled {{ color: {s.muted}; }}
QPushButton#primary {{
    background: {s.accent}; color: {s.on_accent}; border: none; border-bottom: 4px solid {s.accent_dark};
    border-radius: 14px; padding: 12px 26px; font-size: 16px; font-weight: 500;
}}
QPushButton#primary:hover {{ background: {s.accent_hi}; }}
QPushButton#primary:pressed {{ border-bottom-width: 1px; padding-top: 15px; }}
QPushButton#danger {{ background: {s.danger}; color: white; border: none; border-bottom: 4px solid #9c2a2e; }}
QPushButton#ghost {{ background: transparent; border: none; padding: 6px 10px; }}
QPushButton#ghost:hover {{ background: {s.card2}; }}
QSlider {{ min-height: 30px; }}
QSlider::groove:horizontal {{ height: 8px; background: {s.card2}; border: 1px solid {s.border}; border-radius: 5px; }}
QSlider::sub-page:horizontal {{ background: {s.accent}; border-radius: 5px; }}
QSlider::handle:horizontal {{ background: {s.text}; width: 14px; height: 14px; margin: -5px 0; border-radius: 10px; border: 3px solid {s.accent}; }}
QSlider::handle:horizontal:hover {{ border-color: {s.accent_hi}; }}
QLineEdit#num {{ background: {s.card2}; border: 1px solid {s.border}; border-radius: 10px; padding: 5px 6px; font-size: 14px; font-weight: 500; selection-background-color: {s.accent}; selection-color: {s.on_accent}; }}
QLineEdit#num:hover {{ border-color: {s.muted}; }}
QLineEdit#num:focus {{ border: 2px solid {s.accent}; padding: 4px 5px; }}
QLineEdit#numbig {{ background: transparent; border: 1px solid transparent; border-radius: 12px; padding: 0 6px; font-size: 34px; font-weight: 500; selection-background-color: {s.accent}; selection-color: {s.on_accent}; }}
QLineEdit#numbig:hover {{ border-color: {s.border}; background: {s.card2}; }}
QLineEdit#numbig:focus {{ border: 2px solid {s.accent}; background: {s.card2}; }}
QScrollArea, QScrollArea > QWidget > QWidget, QStackedWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {s.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {s.muted}; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QMenu {{ background: {s.card}; border: 1px solid {s.border}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {s.accent}; color: {s.on_accent}; }}
QSpinBox, QComboBox {{ background: {s.card2}; border: 1px solid {s.border}; border-radius: 10px; padding: 6px 10px; font-weight: 500; }}
QComboBox QAbstractItemView {{ background: {s.card}; border: 1px solid {s.border}; selection-background-color: {s.accent}; }}
"""
