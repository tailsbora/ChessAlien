"""Auto-play: physically move the mouse and click the start square, then the end square.

Square -> pixel uses exactly the mapping of the move overlay (`Overlay._cell`): the board region found by the capture
is `[x, y, size]` in absolute physical pixels, the board is flipped when the user plays Black.

The pointer is placed with SendInput *absolute* coordinates, so the Windows pointer-speed slider and "enhance pointer
precision" (mouse acceleration) have no influence on where it lands; the landing spot is read back with GetCursorPos
and corrected if it is off. The user can always take over: moving the real mouse during a move, or pressing Esc,
aborts it (Esc also switches auto-play off).
"""
from __future__ import annotations

import ctypes
import os
import random
import sys
import time
from ctypes import wintypes

import chess

VK_ESCAPE = 0x1B
_INPUT_MOUSE = 0
_MOVE, _ABS, _VIRTUAL, _LDOWN, _LUP = 0x0001, 0x8000, 0x4000, 0x0002, 0x0004
_SM_X, _SM_Y, _SM_W, _SM_H = 76, 77, 78, 79


def square_center(region, flipped: bool, sq: int, jitter: float = 0.0, rng=random) -> tuple[int, int]:
    """Absolute physical pixel at the centre of `sq` (optionally jittered by +-jitter of a cell, never leaving it)."""
    x, y, size = region
    c = size / 8.0
    f, r = chess.square_file(sq), chess.square_rank(sq)
    col, row = (7 - f, r) if flipped else (f, 7 - r)
    j = max(0.0, min(0.4, jitter))
    ox = (rng.uniform(-j, j) if j else 0.0) * c
    oy = (rng.uniform(-j, j) if j else 0.0) * c
    return int(round(x + (col + 0.5) * c + ox)), int(round(y + (row + 0.5) * c + oy))


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class Mouse:
    """Thin Windows mouse driver. Replaceable in tests by anything with the same four methods."""

    def __init__(self):
        self.u = ctypes.windll.user32

    def pos(self) -> tuple[int, int]:
        p = wintypes.POINT()
        self.u.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    def _send(self, flags: int, dx: int = 0, dy: int = 0):
        i = _INPUT(type=_INPUT_MOUSE)
        i.mi = _MOUSEINPUT(dx, dy, 0, flags, 0, 0)
        self.u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT))

    def move(self, x: int, y: int):
        """Absolute move (virtual desktop, pointer-speed independent), then verify / correct."""
        vx, vy = self.u.GetSystemMetrics(_SM_X), self.u.GetSystemMetrics(_SM_Y)
        vw, vh = max(2, self.u.GetSystemMetrics(_SM_W)), max(2, self.u.GetSystemMetrics(_SM_H))
        nx = int(round((x - vx) * 65535.0 / (vw - 1)))
        ny = int(round((y - vy) * 65535.0 / (vh - 1)))
        self._send(_MOVE | _ABS | _VIRTUAL, nx, ny)
        px, py = self.pos()
        if abs(px - x) > 1 or abs(py - y) > 1:  # rounding / odd DPI: pin it exactly
            self.u.SetCursorPos(int(x), int(y))

    def down(self):
        self._send(_LDOWN)

    def up(self):
        self._send(_LUP)

    def esc_down(self) -> bool:
        return bool(self.u.GetAsyncKeyState(VK_ESCAPE) & 0x8000)


class _PynputMouse:
    """macOS / Linux (X11) pointer driver on top of `pynput` (pip install pynput). Same four methods as `Mouse`.

    macOS asks once for Accessibility / Input Monitoring permission; on Wayland sessions synthetic input is blocked by
    the compositor, so auto-play needs an X11 session there. Esc is watched by a background key listener."""

    def __init__(self):
        from pynput import keyboard, mouse  # raises ImportError with a clear message when missing

        self._ctl = mouse.Controller()
        self._btn = mouse.Button.left
        self._esc = False

        def on_press(k):
            if k == keyboard.Key.esc:
                self._esc = True

        def on_release(k):
            if k == keyboard.Key.esc:
                self._esc = False

        self._kl = keyboard.Listener(on_press=on_press, on_release=on_release, daemon=True)
        self._kl.start()

    def pos(self) -> tuple[int, int]:
        x, y = self._ctl.position
        return int(x), int(y)

    def move(self, x: int, y: int):
        self._ctl.position = (int(x), int(y))

    def down(self):
        self._ctl.press(self._btn)

    def up(self):
        self._ctl.release(self._btn)

    def esc_down(self) -> bool:
        return self._esc


if sys.platform != "win32":
    Mouse = _PynputMouse  # the Windows SendInput driver above is Windows-only


class Aborted(Exception):
    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


def _glide(m, tx: int, ty: int, ms: float, cancel, sleep=time.sleep, now=time.perf_counter):
    """Move the pointer to (tx, ty) along a slightly curved eased path. Raises Aborted if the user interferes."""
    sx, sy = m.pos()
    n = max(2, int(ms / 8))
    # gentle arc: a perpendicular bulge so it does not look like a ray
    dx, dy = tx - sx, ty - sy
    dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
    bulge = random.uniform(-0.06, 0.06) * dist
    nxp, nyp = -dy / dist, dx / dist
    last = (sx, sy)
    for i in range(1, n + 1):
        t = i / n
        e = t * t * (3 - 2 * t)  # smoothstep
        k = 4 * e * (1 - e)
        x = int(round(sx + dx * e + nxp * bulge * k))
        y = int(round(sy + dy * e + nyp * bulge * k))
        px, py = m.pos()
        if abs(px - last[0]) > 4 or abs(py - last[1]) > 4:
            raise Aborted("mouse moved by the user")
        if m.esc_down():
            raise Aborted("escape")
        if cancel():
            raise Aborted("position changed")
        m.move(x, y)
        last = (x, y)
        sleep(ms / 1000.0 / n)
    m.move(tx, ty)


def _click(m, cancel, sleep=time.sleep):
    if cancel():
        raise Aborted("position changed")
    m.down()
    sleep(random.uniform(0.025, 0.05))
    m.up()


def play_move(m, region, flipped: bool, frm: int, to: int, promotion: bool = False, cancel=lambda: False,
              speed: float = 1.0, sleep=time.sleep, retry: bool = False) -> str:
    """Click `frm`, then `to` (twice for a promotion: the queen sits on the destination square). Returns "ok"/"aborted: why".

    retry=True is for a second attempt after the board did not change: the first attempt may have left our piece selected
    (clicking it again would *deselect* it), so the destination is clicked first - a selected piece then simply moves."""
    glide = 150.0 / max(0.25, speed)
    try:
        if retry:
            tx, ty = square_center(region, flipped, to, jitter=0.18)
            _glide(m, tx, ty, glide, cancel, sleep)
            sleep(0.05)
            _click(m, cancel, sleep)
            if promotion:
                sleep(0.22)
                _click(m, cancel, sleep)
            sleep(0.35)  # did that complete the move? then the position changed and cancel() aborts the rest
        for sq, again in ((frm, False), (to, promotion)):
            tx, ty = square_center(region, flipped, sq, jitter=0.18)
            _glide(m, tx, ty, glide, cancel, sleep)
            sleep(random.uniform(0.04, 0.09) / max(0.25, speed))
            _click(m, cancel, sleep)
            if again:
                sleep(0.22)
                _click(m, cancel, sleep)
            sleep(random.uniform(0.07, 0.12) / max(0.25, speed))
        return "ok"
    except Aborted as a:
        return "aborted: " + a.why
