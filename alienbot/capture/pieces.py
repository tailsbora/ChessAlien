"""Read a cropped board image into per-square occupancy / colour / piece-type scores.

Theme independent: the background of every square is estimated from its own corners, the piece is the filled
silhouette that differs from it. Piece *type* is matched on the silhouette against either templates learned from a
starting position (calibration) or built-in templates rendered from a chess font.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import chess
import cv2
import numpy as np

CELL = 64
TPL = 24
_ORDER = [chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING]
_GLYPHS = {chess.KING: "\u265a", chess.QUEEN: "\u265b", chess.ROOK: "\u265c", chess.BISHOP: "\u265d", chess.KNIGHT: "\u265e", chess.PAWN: "\u265f"}


def square_of(row: int, col: int, flipped: bool) -> int:
    """Image cell -> chess square. flipped = black at the bottom."""
    if flipped:
        return chess.square(7 - col, row)
    return chess.square(col, 7 - row)


@dataclass
class Cell:
    occupied: bool = False
    white: bool | None = None  # piece colour
    scores: np.ndarray = field(default_factory=lambda: np.zeros(6, np.float32))  # per _ORDER
    mask: np.ndarray | None = None  # TPL x TPL float silhouette
    area: float = 0.0
    bg: tuple = (0.0, 0.0, 0.0)  # background colour at the cell centre
    lum: float = 0.0  # median luminance inside the piece (colour is decided across the whole board, see read())
    cx: float = 0.5  # horizontal centre of the piece inside its cell (a dragged piece is off-centre, a dropped one snaps to 0.5)
    forced: int | None = None  # piece type decided by the whole-board assignment (counts + consensus), see _assign_types

    @property
    def ptype(self) -> int | None:
        if not self.occupied:
            return None
        if self.forced is not None:
            return self.forced
        return _ORDER[int(self.scores.argmax())]


def _glyph_templates() -> dict[int, np.ndarray]:
    from PIL import Image, ImageDraw, ImageFont

    out = {}
    font = None
    for name in ("seguisym.ttf", "arial.ttf", "DejaVuSans.ttf"):
        for base in (r"C:\Windows\Fonts", "/usr/share/fonts/truetype/dejavu"):
            p = os.path.join(base, name)
            if os.path.exists(p):
                try:
                    font = ImageFont.truetype(p, 56)
                    break
                except OSError:
                    pass
        if font:
            break
    if font is None:
        return out
    for pt, ch in _GLYPHS.items():
        im = Image.new("L", (CELL, CELL), 0)
        d = ImageDraw.Draw(im)
        bbox = d.textbbox((0, 0), ch, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((CELL - w) / 2 - bbox[0], (CELL - h) / 2 - bbox[1] + 2), ch, fill=255, font=font)
        out[pt] = _norm(np.asarray(im, np.float32) / 255.0)
    return out


def _norm(mask64: np.ndarray) -> np.ndarray:
    m = cv2.resize(mask64, (TPL, TPL), interpolation=cv2.INTER_AREA)
    m = cv2.GaussianBlur(m, (0, 0), 0.9)
    return m


def _ncc(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 0.0


_YY, _XX = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
_PLANE = np.stack([np.ones((CELL, CELL), np.float32), _XX / CELL, _YY / CELL], axis=-1)  # H,W,3
_RING = np.zeros((CELL, CELL), bool)
_RING[1:4, :] = True
_RING[-4:-1, :] = True
_RING[:, 1:4] = True
_RING[:, -4:-1] = True
_RING_A = _PLANE[_RING]  # n,3


def _bg_image(cell: np.ndarray, tpl: np.ndarray | None = None) -> np.ndarray:
    """Robust per-cell background: plane fit (handles glass/gradient themes) on the border ring. `tpl` is the empty-square
    appearance of this colour of square (textured / inset boards); the plane then only models tint + gradient on top."""
    if tpl is not None:
        vals = (cell - tpl)[_RING]
    else:
        vals = cell[_RING]  # n,3
    keep = np.ones(len(vals), bool)
    coef = None
    for _ in range(3):
        coef, *_ = np.linalg.lstsq(_RING_A[keep], vals[keep], rcond=None)
        res = np.linalg.norm(_RING_A @ coef - vals, axis=1)
        thr = max(9.0, 2.5 * float(np.median(res[keep])))
        new = res < thr
        if new.sum() < 40:
            break
        keep = new
    return _PLANE @ coef + (tpl if tpl is not None else 0.0)  # H,W,3


def _fill_holes(mask: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    ff = np.pad(mask, 1).copy()
    cv2.floodFill(ff, None, (0, 0), 2)
    holes = (ff[1:-1, 1:-1] == 0).astype(np.uint8)
    return np.maximum(mask, holes)


MAX_SETS = 6


def _set_similarity(a: dict, b: dict) -> float:
    """How alike two template sets are (mean over types of best cross-NCC)."""
    vals = []
    for pt in _ORDER:
        if pt in a and pt in b:
            vals.append(max(_ncc(x, y) for x in a[pt] for y in b[pt]))
    return float(np.mean(vals)) if len(vals) == 6 else 0.0


class PieceReader:
    """Piece shapes are *learned* from the starting position of whatever site / piece set is on screen (we know which
    piece stands where), so any artwork works. Sets of several styles are remembered (library) for mid-game launches."""

    def __init__(self, learned_path: str | None = None):
        self.glyphs = _glyph_templates()
        self._cache: dict = {}
        self._tkey = None
        self.sets: list[dict[int, list[np.ndarray]]] = []
        self.learned: dict[int, list[np.ndarray]] = {}
        self.learned_path = learned_path
        if learned_path and os.path.exists(learned_path):
            self.load(learned_path)

    # ---------------------------------------------------------------- templates
    def has_learned(self) -> bool:
        return len(self.learned) == 6

    def load(self, path: str):
        z = np.load(path)
        sets: dict[int, dict] = {}
        for k in z.files:
            if k.startswith("t") and k[1:].isdigit():  # legacy single set
                sets.setdefault(0, {})[int(k[1:])] = list(z[k])
            elif k.startswith("s") and "_t" in k:
                i, pt = k[1:].split("_t")
                sets.setdefault(int(i) + 1, {})[int(pt)] = list(z[k])
        self.sets = [sets[i] for i in sorted(sets)]
        self.learned = self.sets[-1] if self.sets else {}

    def save(self, path: str | None = None):
        path = path or self.learned_path
        if not path:
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sets = list(self.sets)
        if self.learned and not any(x is self.learned for x in sets):
            sets.append(self.learned)
        out = {}
        for i, st in enumerate(sets[-MAX_SETS:]):
            for pt, v in st.items():
                out[f"s{i}_t{pt}"] = np.stack(v)
        np.savez(path, **out)

    def learn_start(self, cells: list[list[Cell]], flipped: bool) -> bool:
        """Memorise this board's piece shapes from the STARTING position: a1/h1 = rook, b1/g1 = knight, c1/f1 = bishop,
        d1 = queen, e1 = king, rank 2 = pawns (and mirrored for black). Pure position -> type mapping, so it works for
        any artwork. The set is added to the library; a near-identical earlier set is replaced by it."""
        board = chess.Board()
        fresh: dict[int, list[np.ndarray]] = {}
        for r in range(8):  # safety: the colours on screen must agree with the orientation, or we would memorise wrong types
            for c in range(8):
                cell = cells[r][c]
                p = board.piece_at(square_of(r, c, flipped))
                if (p is None) == cell.occupied or (p is not None and bool(p.color) != bool(cell.white)):
                    return False
        for r in range(8):
            for c in range(8):
                cell = cells[r][c]
                p = board.piece_at(square_of(r, c, flipped))
                if p is None or not cell.occupied or cell.mask is None:
                    continue
                lst = fresh.setdefault(p.piece_type, [])
                if not lst or max(_ncc(cell.mask, t) for t in lst) < 0.985:
                    lst.append(cell.mask.copy())
        if len(fresh) < 6:
            return False
        self.sets = [x for x in self.sets if _set_similarity(x, fresh) < 0.93]
        self.sets.append(fresh)
        self.sets = self.sets[-MAX_SETS:]
        self.learned = fresh
        self._cache.clear()
        self.save()
        return True

    def rescore(self, cells: list[list[Cell]]) -> None:
        """Mid-game start: pick the remembered piece style that fits what is on screen, then re-type the cells."""
        occ = [x for row in cells for x in row if x.occupied and x.mask is not None]
        if not occ:
            return
        cands = [x for x in self.sets if len(x) == 6]
        if self.learned and len(self.learned) == 6 and not any(x is self.learned for x in cands):
            cands.append(self.learned)
        if len(cands) > 1:
            def fit(st):
                return float(np.mean([max(_ncc(x.mask, t) for pt in _ORDER for t in st[pt]) for x in occ]))

            best = max(cands, key=fit)
            if best is not self.learned:
                self.learned = best
                self._cache.clear()
        for x in occ:
            x.scores = self._score(x.mask)

    def learn(self, cells: list[list[Cell]], board: chess.Board, flipped: bool, max_per_type: int = 10) -> int:
        """Add silhouettes of confirmed pieces (position known from move tracking) as templates."""
        added = 0
        for r in range(8):  # only learn from a screen that agrees with the tracked board (colours + occupancy)
            for c in range(8):
                cell = cells[r][c]
                p = board.piece_at(square_of(r, c, flipped))
                if (p is None) == cell.occupied or (p is not None and bool(p.color) != bool(cell.white)):
                    return 0
        for r in range(8):
            for c in range(8):
                cell = cells[r][c]
                if not cell.occupied or cell.mask is None:
                    continue
                sq = square_of(r, c, flipped)
                p = board.piece_at(sq)
                if p is None:
                    continue
                lst = self.learned.setdefault(p.piece_type, [])
                if lst and max(_ncc(cell.mask, t) for t in lst) > 0.985:
                    continue
                if len(lst) >= max_per_type:
                    lst.pop(0)
                lst.append(cell.mask.copy())
                added += 1
        return added

    # ---------------------------------------------------------------- reading
    def analyse_cell(self, cell_rgb: np.ndarray, tpl: np.ndarray | None = None) -> Cell:
        cell = cell_rgb.astype(np.float32)
        bg = _bg_image(cell, tpl)
        diff = np.linalg.norm(cell - bg, axis=2)
        bgc = tuple(float(v) for v in bg[CELL // 2, CELL // 2])
        m = (diff > 24).astype(np.uint8)
        m[:5, :] = 0
        m[-5:, :] = 0
        m[:, :5] = 0
        m[:, -5:] = 0
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8), iterations=2)
        m = _fill_holes(m)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        if n <= 1:
            return Cell(bg=bgc)
        k = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
        area = float(stats[k, cv2.CC_STAT_AREA]) / (CELL * CELL)
        height = float(stats[k, cv2.CC_STAT_HEIGHT]) / CELL
        # legal-move dots / hint circles are small and squat; real pieces are at least ~40% of a cell tall
        if area < 0.065 or height < 0.38:
            return Cell(area=area, bg=bgc)
        comp = (lab == k).astype(np.uint8)
        inner = cv2.erode(comp, np.ones((5, 5), np.uint8))
        if inner.sum() < 20:
            inner = comp
        lum = (0.299 * cell[..., 0] + 0.587 * cell[..., 1] + 0.114 * cell[..., 2])[inner > 0]
        lm = float(np.median(lum))
        white = lm > 135
        mask = _norm(comp.astype(np.float32))
        c = Cell(True, white, np.zeros(6, np.float32), mask, area, bgc, lm)
        c.cx = float(np.nonzero(comp)[1].mean()) / CELL
        c.scores = self._score(mask)
        return c

    def _score(self, mask: np.ndarray) -> np.ndarray:
        s = np.full(6, -1.0, np.float32)
        for i, pt in enumerate(_ORDER):
            tpls = self.learned.get(pt) if self.has_learned() else None
            if not tpls:
                g = self.glyphs.get(pt)
                tpls = [g] if g is not None else []
            if tpls:
                s[i] = max(_ncc(mask, t) for t in tpls)
        return s

    @staticmethod
    def _empty_templates(img: np.ndarray) -> list[np.ndarray]:
        """What an EMPTY light / dark square looks like on this board: per-pixel median over all squares of that colour
        (pieces cover well under half of the pixels of any one position, so the median is the bare square). Handles
        textured, cracked or inset square artwork that a flat colour model reads as pieces."""
        f = img.astype(np.float32)
        out = []
        for par in (0, 1):
            stack = np.stack([f[r * CELL:(r + 1) * CELL, c * CELL:(c + 1) * CELL] for r in range(8) for c in range(8) if (r + c) % 2 == par])
            med = np.median(stack, axis=0)
            for _ in range(2):  # refine on the bare-looking half only (pieces / tinted squares pull the plain median)
                dev = np.abs(stack - med).mean(axis=(1, 2, 3))
                keep = np.argsort(dev)[: max(8, len(dev) // 2)]
                med = np.median(stack[keep], axis=0)
            out.append(med)
        return out

    def clear_cache(self):
        self._cache.clear()

    def read(self, board_rgb: np.ndarray) -> list[list[Cell]]:
        img = cv2.resize(board_rgb, (CELL * 8, CELL * 8), interpolation=cv2.INTER_AREA)
        out = []
        tpls = self._empty_templates(img)
        tkey = np.stack([cv2.resize(t, (8, 8), interpolation=cv2.INTER_AREA) for t in tpls])
        if self._tkey is None or float(np.abs(self._tkey - tkey).mean()) > 1.0:
            self._cache.clear()
            self._tkey = tkey
        for r in range(8):
            row = []
            for c in range(8):
                crop = img[r * CELL : (r + 1) * CELL, c * CELL : (c + 1) * CELL]
                small = cv2.resize(crop, (16, 16), interpolation=cv2.INTER_AREA).astype(np.int16)
                hit = self._cache.get((r, c))
                if hit is not None and float(np.abs(hit[0] - small).mean()) < 1.2:
                    row.append(hit[1])
                else:
                    cell = self.analyse_cell(crop, tpls[(r + c) % 2])
                    self._cache[(r, c)] = (small, cell)
                    row.append(cell)
            out.append(row)
        self._assign_colours(out)
        self._assign_types(out)
        return out

    # standard army per side; extra slots (penalised) allow promoted pieces
    _SLOTS = [(chess.PAWN, 8, 0.0), (chess.KNIGHT, 2, 0.0), (chess.BISHOP, 2, 0.0), (chess.ROOK, 2, 0.0), (chess.QUEEN, 1, 0.0),
              (chess.KING, 1, -1.0), (chess.QUEEN, 8, 0.03), (chess.ROOK, 2, 0.03), (chess.BISHOP, 2, 0.03), (chess.KNIGHT, 2, 0.03)]

    def _assign_types(self, cells: list[list[Cell]]) -> None:
        """Decide all piece types of the board together instead of one by one:
        * pieces with (almost) identical silhouettes share their scores (consensus, kills one-off misreads);
        * each side has at most 8 pawns / 2 knights / 2 bishops / 2 rooks / 1 queen / exactly 1 king (+ promotions),
          solved as an optimal assignment."""
        occ = [x for row in cells for x in row if x.occupied and x.mask is not None]
        for x in occ:
            x.forced = None
        if len(occ) < 2:
            return
        S = np.array([x.scores for x in occ], np.float32)
        if float(S.max()) <= -0.99:
            return
        n = len(occ)
        parent = list(range(n))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(n):
            for j in range(i + 1, n):
                if _ncc(occ[i].mask, occ[j].mask) >= 0.965:
                    parent[find(i)] = find(j)
        groups: dict[int, list[int]] = {}
        for i in range(n):
            groups.setdefault(find(i), []).append(i)
        S2 = S.copy()
        for g in groups.values():
            if len(g) > 1:
                S2[g] = S[g].mean(axis=0)
        try:
            from scipy.optimize import linear_sum_assignment
        except Exception:
            return
        for colour in (True, False):
            idx = [i for i, x in enumerate(occ) if bool(x.white) == colour]
            if not idx:
                continue
            slots = [(pt, pen) for pt, k, pen in self._SLOTS for _ in range(k)]
            cost = np.array([[-S2[i, _ORDER.index(pt)] + pen for pt, pen in slots] for i in idx])
            rows, cols = linear_sum_assignment(cost)
            for r_, c_ in zip(rows, cols):
                occ[idx[r_]].forced = slots[c_][0]

    @staticmethod
    def _assign_colours(cells: list[list[Cell]]) -> None:
        """Side = brighter vs darker group of pieces on this board (works for any piece colours, e.g. cream/brown,
        red/blue). Falls back to an absolute threshold when only one colour is visible."""
        occ = [x for row in cells for x in row if x.occupied]
        for x in occ:  # cells are cached objects: always start from the absolute rule
            x.white = x.lum > 135
        if len(occ) < 6:
            return
        nw = sum(1 for x in occ if x.white)
        if min(nw, len(occ) - nw) >= 2:  # the normal case (light vs dark pieces): the fixed rule is the most stable
            return
        lums = np.sort(np.array([x.lum for x in occ]))
        best, thr = 0.0, None
        for i in range(2, len(lums) - 1):
            lo, hi = lums[:i], lums[i:]
            w = len(lo) * len(hi) / len(lums) ** 2 * (hi.mean() - lo.mean()) ** 2
            if w > best:
                best, thr = w, (lums[i - 1] + lums[i]) / 2
        if thr is not None and lums[len(lums) - 1] - lums[0] > 45 and (np.sqrt(best)) > 22:
            for x in occ:
                x.white = bool(x.lum > thr)
