"""Locate a chess board on a screenshot.

Method: a chess board has a 7x7 lattice of inner corners where the luminance forms a 2x2 saddle with alternating
sign. For every candidate square size we compute the saddle response map (via an integral image), sum it over the
lattice with alternating signs (separable -> cheap) and keep the strongest coherent response.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class BoardRect:
    x: int
    y: int
    size: int  # full side length in pixels
    score: float = 0.0

    def as_tuple(self):
        return self.x, self.y, self.size


def _luma(img: np.ndarray) -> np.ndarray:
    return (0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]).astype(np.float32)


def _saddle(I: np.ndarray, q: int) -> np.ndarray:
    """Response R[y,x] for an inner corner at integer pixel (x,y); I is the (H+1,W+1) integral image."""
    H, W = I.shape[0] - 1, I.shape[1] - 1

    def box(y0, x0, y1, x1):  # sum over [y0,y1) x [x0,x1) for all valid corner positions
        return I[y1, x1] - I[y0, x1] - I[y1, x0] + I[y0, x0]

    ys = slice(q, H - q + 1)
    xs = slice(q, W - q + 1)
    out = np.zeros((H, W), np.float32)
    # corner (x,y) -> quadrants
    def sh(dy, dx):
        return I[q + dy : H - q + 1 + dy, q + dx : W - q + 1 + dx]

    TL = sh(0, 0) - sh(-q, 0) - sh(0, -q) + sh(-q, -q)
    TR = sh(0, q) - sh(-q, q) - sh(0, 0) + sh(-q, 0)
    BL = sh(q, 0) - sh(0, 0) - sh(q, -q) + sh(0, -q)
    BR = sh(q, q) - sh(0, q) - sh(q, 0) + sh(0, 0)
    out[ys, xs] = (TL + BR - TR - BL) / float(q * q)
    return out


def _lattice_score(R: np.ndarray, c: float, cap: float):
    """Alternating-sign sum of R over a 7x7 lattice with spacing c. Returns score map indexed by top-left corner."""
    H, W = R.shape
    Rc = np.clip(R, -cap, cap)
    ci = [int(round(c * k)) for k in range(7)]
    span = ci[-1]
    if span >= min(H, W):
        return None
    h2, w2 = H - span, W - span
    # sum along x with alternating sign
    A = np.zeros((H, w2), np.float32)
    for k, off in enumerate(ci):
        A += (1 if k % 2 == 0 else -1) * Rc[:, off : off + w2]
    B = np.zeros((h2, w2), np.float32)
    for k, off in enumerate(ci):
        B += (1 if k % 2 == 0 else -1) * A[off : off + h2, :]
    return B / 49.0


def find_board(img: np.ndarray, min_cell: int = 22, max_cell: int | None = None, down: int = 2) -> BoardRect | None:
    """img: RGB uint8 HxWx3. Returns the board rectangle or None."""
    H, W = img.shape[:2]
    max_cell = max_cell or min(H, W) // 8
    L = _luma(img)
    if down > 1:
        Ls = cv2.resize(L, (W // down, H // down), interpolation=cv2.INTER_AREA)
    else:
        Ls = L
    I = np.zeros((Ls.shape[0] + 1, Ls.shape[1] + 1), np.float64)
    I[1:, 1:] = Ls.cumsum(0).cumsum(1)
    best = (0.0, None)
    scores = []
    lo, hi = max(6, min_cell // down), max_cell // down

    def probe(c):
        nonlocal best
        q = max(2, int(round(c * 0.12)))
        R = _saddle(I, q)
        S = _lattice_score(R, c, cap=255.0)
        if S is None:
            return
        S = np.abs(S)
        j = int(S.argmax())
        y, x = divmod(j, S.shape[1])
        scores.append(float(S[y, x]))
        if S[y, x] > best[0]:
            best = (float(S[y, x]), (c, x, y))

    tried = set()
    for c in range(lo, hi + 1, 2):  # coarse pass
        tried.add(c)
        probe(c)
    if best[1] is not None:  # fine pass around the winner
        for c in (best[1][0] - 1, best[1][0] + 1):
            if lo <= c <= hi and c not in tried:
                probe(c)
    if best[1] is None:
        return None
    sc, (c, x, y) = best
    med = float(np.median(scores)) if scores else 0.0
    if sc < 6.0 or sc < 2.5 * med:
        return None
    # refine at full resolution with fractional cell sizes
    return _refine(L, (x * down, y * down), c * down, sc, down)


def _refine(L: np.ndarray, corner: tuple[int, int], c0: float, sc: float, down: int) -> BoardRect:
    # work on a crop around the board only (much faster than the full screen)
    H0, W0 = L.shape
    cx0, cy0 = corner
    m = int(c0 * 1.6)
    ox, oy = max(0, cx0 - m), max(0, cy0 - m)
    ex, ey = min(W0, cx0 + int(c0 * 8.6)), min(H0, cy0 + int(c0 * 8.6))
    L = L[oy:ey, ox:ex]
    H, W = L.shape
    I = np.zeros((H + 1, W + 1), np.float64)
    I[1:, 1:] = L.cumsum(0).cumsum(1)
    cx, cy = cx0 - ox, cy0 - oy
    best = (-1.0, None)
    for c in np.arange(c0 - down * 1.5, c0 + down * 1.5 + 0.01, 0.5):
        q = max(2, int(round(c * 0.12)))
        R = _saddle(I, q)
        x0, x1 = max(q, cx - 2 * down), cx + 2 * down + 1
        y0, y1 = max(q, cy - 2 * down), cy + 2 * down + 1
        ci = [int(round(c * k)) for k in range(7)]
        if ci[-1] + y1 >= H - q or ci[-1] + x1 >= W - q:
            continue
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                tot = 0.0
                for i in range(7):
                    for j in range(7):
                        tot += (1 if (i + j) % 2 == 0 else -1) * float(np.clip(R[yy + ci[i], xx + ci[j]], -255, 255))
                tot = abs(tot) / 49.0
                if tot > best[0]:
                    best = (tot, (c, xx, yy))
    c, xx, yy = best[1]
    size = int(round(c * 8))
    return BoardRect(int(round(xx - c)) + ox, int(round(yy - c)) + oy, size, float(best[0]))
