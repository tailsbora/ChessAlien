"""Piece artwork for the review board.

* The pieces are always the chess.com ones: a bundled set (`alienbot/assets/pieces`, cut from a chess.com board) is used out
  of the box, and the live board on the user's screen replaces them whenever it shows the pieces LARGER than what is stored
  (so zooming the board once upgrades the quality for good). Nothing is downloaded.
* Built-in flat vector pieces (`paint_vector`) exist only as a last resort when no sprite file can be read.
"""
from __future__ import annotations

import json
import os

import chess
import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPixmap

from ..config import APP_DIR

SPRITE_DIR = os.path.join(APP_DIR, "pieces")
BUNDLED_DIR = os.path.join(os.path.dirname(__file__), "..", "assets", "pieces")
META = "meta.json"
MIN_CELL = 44  # px per square needed to cut usable artwork
OUT = 256  # sprites are stored on a canvas of this size so boards of any size give pieces of the same scale
_NAMES = {chess.PAWN: "p", chess.KNIGHT: "n", chess.BISHOP: "b", chess.ROOK: "r", chess.QUEEN: "q", chess.KING: "k"}


def sprite_name(color: bool, ptype: int) -> str:
    return ("w" if color else "b") + _NAMES[ptype]


ALL_KEYS = [sprite_name(c, t) for c in (True, False) for t in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)]


# ================================================================================================ sprite extraction
def _cell_boxes(size: int) -> list[list[tuple[int, int, int, int]]]:
    e = [round(i * size / 8) for i in range(9)]
    return [[(e[c], e[r], e[c + 1], e[r + 1]) for c in range(8)] for r in range(8)]


def _fit(crop: np.ndarray, c: int) -> np.ndarray:
    if crop.shape[0] == c and crop.shape[1] == c:
        return crop
    return cv2.resize(crop, (c, c), interpolation=cv2.INTER_AREA)


def extract_sprites(img: np.ndarray, board_fen: str, flipped: bool, have: set[str] | None = None) -> dict[str, np.ndarray] | None:
    """Cut piece sprites (RGBA uint8) out of a screenshot of the board (square RGB array).

    `board_fen` says which piece stands on which square. Squares that look highlighted (last move, selected piece) are skipped.
    Returns None when the screenshot does not agree with the position (a move happened between FEN and grab, wrong crop...).
    """
    h, w = img.shape[:2]
    if h != w or h < 8 * MIN_CELL:
        return None  # too small a board: the artwork would be blurry
    c = h // 8
    boxes = _cell_boxes(h)
    board = chess.Board(None)
    board.set_board_fen(board_fen.split()[0])
    cells: dict[tuple[int, int], np.ndarray] = {}
    for r in range(8):
        for col in range(8):
            y0, x0, y1, x1 = boxes[r][col][1], boxes[r][col][0], boxes[r][col][3], boxes[r][col][2]
            cells[(r, col)] = _fit(img[y0:y1, x0:x1], c).astype(np.float32)

    def square(r, col):
        f, rk = (7 - col, r) if flipped else (col, 7 - r)
        return chess.square(f, rk)

    # empty-square reference per square colour
    ref = {}
    for parity in (0, 1):
        stack = [cells[(r, col)] for r in range(8) for col in range(8) if (r + col) % 2 == parity and board.piece_at(square(r, col)) is None]
        if len(stack) < 3:
            return None
        med = np.median(np.stack(stack), axis=0)
        for _ in range(2):  # drop deviants (highlights) and re-take the median
            dev = [float(np.abs(s - med).mean()) for s in stack]
            keep = [s for s, d in zip(stack, dev) if d <= max(6.0, float(np.median(dev)) * 2.5)]
            if len(keep) >= 3:
                med = np.median(np.stack(keep), axis=0)
        ref[parity] = med

    k = max(3, c // 12)
    out: dict[str, np.ndarray] = {}
    for r in range(8):
        for col in range(8):
            cell, bg = cells[(r, col)], ref[(r + col) % 2]
            corners = np.concatenate([a.reshape(-1, 3) for a in (cell[:k, :k], cell[:k, -k:], cell[-k:, :k], cell[-k:, -k:])])
            cbg = np.concatenate([a.reshape(-1, 3) for a in (bg[:k, :k], bg[:k, -k:], bg[-k:, :k], bg[-k:, -k:])])
            tinted = float(np.abs(corners - cbg).mean()) > 10.0
            sq = square(r, col)
            pc = board.piece_at(sq)
            d = np.abs(cell - bg).max(axis=2)
            if tinted:
                continue
            mask0 = (d > 30).astype(np.uint8)
            # coordinate labels (file letters bottom-right, rank digits top-left) are drawn in the OTHER square colour:
            # remove those pixels in the two corner boxes so they cannot stick to the piece
            other = np.abs(cell - ref[1 - (r + col) % 2]).max(axis=2) < 16
            box = np.zeros((c, c), bool)
            bw = int(c * 0.4)
            box[c - bw:, c - bw:] = True
            box[:bw, :bw] = True
            lab = cv2.dilate((other & box).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2) > 0  # + anti-aliased fringe
            mask0[lab & box] = 0
            # fill: everything not reachable from the border over background-looking pixels is inside the piece
            m = np.pad(mask0, 1)
            flood = (1 - m).astype(np.uint8)
            ff = flood.copy()
            cv2.floodFill(ff, np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8), (0, 0), 2)
            outside = (ff == 2)[1:-1, 1:-1]
            inside = (~outside).astype(np.uint8)
            ko = max(3, c // 22)  # coordinate letters / digits printed in the corner of a square are thin: opening drops them
            inside = cv2.morphologyEx(inside, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ko, ko)))
            n, lab, stats, _ = cv2.connectedComponentsWithStats(inside, connectivity=8)
            area = 0
            if n > 1:
                big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                area = int(stats[big, cv2.CC_STAT_AREA])
                inside = (lab == big).astype(np.uint8)
            occupied = area > 0.10 * c * c
            if occupied != (pc is not None):
                return None  # the screen disagrees with the position
            if pc is None:
                continue
            key = sprite_name(pc.color, pc.piece_type)
            if key in out or (have is not None and key in have):
                continue
            ys, xs = np.nonzero(inside)
            if ys.min() <= 1 or xs.min() <= 1 or ys.max() >= c - 2 or xs.max() >= c - 2:
                continue  # touches the cell edge: the artwork would be cut
            er = cv2.erode(inside, np.ones((3, 3), np.uint8))
            di = cv2.dilate(inside, np.ones((3, 3), np.uint8))
            ring = (di > 0) & (er == 0)
            dref = max(40.0, float(np.percentile(d[ring], 85))) if ring.any() else 80.0
            alpha = np.where(er > 0, 1.0, np.where(di > 0, np.clip(d / dref, 0.0, 1.0), 0.0)).astype(np.float32)
            a3 = np.maximum(alpha, 1e-3)[..., None]
            fg = np.where(alpha[..., None] > 0.2, np.clip((cell - (1 - alpha[..., None]) * bg) / a3, 0, 255), cell)
            # see-through gaps (king / knight arches) show the board, not the square the sprite was cut from
            alpha = np.where((er > 0) & (d < 10), 0.0, alpha).astype(np.float32)
            rgba = np.dstack([fg, alpha * 255.0]).astype(np.uint8)
            y0, y1, x0, x1 = max(0, ys.min() - 2), min(c, ys.max() + 3), max(0, xs.min() - 2), min(c, xs.max() + 3)
            full = np.zeros((c, c, 4), np.uint8)
            full[y0:y1, x0:x1] = rgba[y0:y1, x0:x1]
            out[key] = _normalise(full)
    return out


def _normalise(rgba: np.ndarray) -> np.ndarray:
    """Resize to OUT x OUT: premultiplied Lanczos, then re-sharpen the alpha edge so outlines stay crisp when enlarged."""
    c = rgba.shape[0]
    if c == OUT:
        return rgba
    f = rgba.astype(np.float32)
    a = f[..., 3:4] / 255.0
    pre = np.concatenate([f[..., :3] * a, f[..., 3:4]], axis=2)
    interp = cv2.INTER_AREA if c > OUT else cv2.INTER_LANCZOS4
    r = cv2.resize(pre, (OUT, OUT), interpolation=interp)
    al = np.clip(r[..., 3] / 255.0, 0, 1)
    if c < OUT:  # steepen the soft edge created by enlarging (about 1 px wide again at the new size)
        k = min(4.0, OUT / c * 1.6)
        al = np.clip((al - 0.5) * k + 0.5, 0, 1)
    rgb = np.where(al[..., None] > 0.01, r[..., :3] / np.maximum(r[..., 3:4] / 255.0, 1e-3), 0)
    return np.clip(np.dstack([rgb, al * 255.0]), 0, 255).astype(np.uint8)


def _meta(folder: str) -> dict:
    try:
        with open(os.path.join(folder, META), "r", encoding="utf-8") as f:
            return {k: int(v) for k, v in json.load(f).items()}
    except (OSError, ValueError):
        return {}


def save_sprites(sprites: dict[str, np.ndarray], cell: int = 0):
    """Store sprites; `cell` = size in screen pixels of one square they were cut from (quality marker)."""
    os.makedirs(SPRITE_DIR, exist_ok=True)
    meta = _meta(SPRITE_DIR)
    for k, a in sprites.items():
        cv2.imwrite(os.path.join(SPRITE_DIR, k + ".png"), cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA))
        meta[k] = int(cell)
    with open(os.path.join(SPRITE_DIR, META), "w", encoding="utf-8") as f:
        json.dump(meta, f)


def saved_keys() -> set[str]:
    try:
        return {f[:-4] for f in os.listdir(SPRITE_DIR) if f.endswith(".png") and f[:-4] in ALL_KEYS}
    except OSError:
        return set()


def best_cells() -> dict[str, int]:
    """Quality (source square size in px) of the sprite currently in use for each key - captured or bundled, whichever is bigger."""
    out = {}
    for folder in (BUNDLED_DIR, SPRITE_DIR):
        meta = _meta(folder)
        for k in ALL_KEYS:
            if os.path.exists(os.path.join(folder, k + ".png")):
                out[k] = max(out.get(k, 0), meta.get(k, 1))
    return out


# ================================================================================================ vector pieces
def _poly(pts):
    p = QPainterPath(QPointF(*pts[0]))
    for q in pts[1:]:
        p.lineTo(QPointF(*q))
    p.closeSubpath()
    return p


def _base(p: QPainterPath, y0=80.0, y1=90.0):
    p.addRoundedRect(QRectF(22, y0, 56, y1 - y0), 4, 4)


def _piece_paths(t: int) -> tuple[QPainterPath, list[QPainterPath]]:
    """(filled silhouette, detail strokes) on a 100x100 grid."""
    body = QPainterPath()
    det: list[QPainterPath] = []
    if t == chess.PAWN:
        body.addEllipse(QPointF(50, 30), 13, 13)
        body.addRoundedRect(QRectF(36, 44, 28, 8), 4, 4)
        s = QPainterPath(QPointF(40, 52))
        s.cubicTo(QPointF(40, 66), QPointF(34, 72), QPointF(29, 80))
        s.lineTo(QPointF(71, 80))
        s.cubicTo(QPointF(66, 72), QPointF(60, 66), QPointF(60, 52))
        s.closeSubpath()
        body = body.united(s)
        _base(body)
    elif t == chess.ROOK:
        body = _poly([(27, 14), (38, 14), (38, 22), (44, 22), (44, 14), (56, 14), (56, 22), (62, 22), (62, 14), (73, 14), (73, 34), (66, 40), (68, 70), (74, 70), (74, 80), (26, 80), (26, 70), (32, 70), (34, 40), (27, 34)])
        _base(body, 78, 90)
        d = QPainterPath(QPointF(28, 34))
        d.lineTo(QPointF(72, 34))
        det.append(d)
    elif t == chess.KNIGHT:
        body = QPainterPath(QPointF(28, 82))
        body.cubicTo(QPointF(28, 62), QPointF(34, 50), QPointF(46, 42))
        body.cubicTo(QPointF(40, 40), QPointF(36, 34), QPointF(37, 27))
        body.lineTo(QPointF(40, 22))
        body.lineTo(QPointF(41, 12))
        body.lineTo(QPointF(49, 18))
        body.cubicTo(QPointF(66, 20), QPointF(76, 38), QPointF(74, 58))
        body.cubicTo(QPointF(73, 68), QPointF(72, 76), QPointF(74, 82))
        body.closeSubpath()
        _base(body, 80, 90)
        d = QPainterPath(QPointF(37, 30))
        d.cubicTo(QPointF(32, 34), QPointF(28, 38), QPointF(26, 42))
        det.append(d)
    elif t == chess.BISHOP:
        body.addEllipse(QPointF(50, 12), 5.5, 5.5)
        mitre = QPainterPath(QPointF(50, 18))
        mitre.cubicTo(QPointF(68, 28), QPointF(68, 46), QPointF(60, 56))
        mitre.lineTo(QPointF(40, 56))
        mitre.cubicTo(QPointF(32, 46), QPointF(32, 28), QPointF(50, 18))
        body = body.united(mitre)
        body.addRoundedRect(QRectF(30, 56, 40, 8), 4, 4)
        s = QPainterPath(QPointF(38, 64))
        s.cubicTo(QPointF(38, 72), QPointF(34, 76), QPointF(28, 80))
        s.lineTo(QPointF(72, 80))
        s.cubicTo(QPointF(66, 76), QPointF(62, 72), QPointF(62, 64))
        s.closeSubpath()
        body = body.united(s)
        _base(body)
        d = QPainterPath(QPointF(55, 26))
        d.lineTo(QPointF(45, 40))
        det.append(d)
    elif t == chess.QUEEN:
        for x in (22, 36, 50, 64, 78):
            body.addEllipse(QPointF(x, 16 if x in (36, 64) else 20 if x == 50 else 24), 5, 5)
        crown = _poly([(24, 28), (34, 62), (66, 62), (76, 28), (64, 46), (62, 24), (50, 46), (38, 24), (36, 46)])
        body = body.united(crown)
        body.addRoundedRect(QRectF(32, 62, 36, 8), 4, 4)
        s = QPainterPath(QPointF(36, 70))
        s.cubicTo(QPointF(36, 74), QPointF(32, 77), QPointF(28, 80))
        s.lineTo(QPointF(72, 80))
        s.cubicTo(QPointF(68, 77), QPointF(64, 74), QPointF(64, 70))
        s.closeSubpath()
        body = body.united(s)
        _base(body)
    else:  # king
        body.addRoundedRect(QRectF(46.5, 6, 7, 24), 2, 2)
        body.addRoundedRect(QRectF(39, 13, 22, 7), 2, 2)
        dome = QPainterPath(QPointF(50, 32))
        dome.cubicTo(QPointF(80, 26), QPointF(84, 56), QPointF(68, 62))
        dome.lineTo(QPointF(32, 62))
        dome.cubicTo(QPointF(16, 56), QPointF(20, 26), QPointF(50, 32))
        body = body.united(dome)
        body.addRoundedRect(QRectF(30, 62, 40, 8), 4, 4)
        s = QPainterPath(QPointF(36, 70))
        s.cubicTo(QPointF(36, 74), QPointF(32, 77), QPointF(28, 80))
        s.lineTo(QPointF(72, 80))
        s.cubicTo(QPointF(68, 77), QPointF(64, 74), QPointF(64, 70))
        s.closeSubpath()
        body = body.united(s)
        _base(body)
        d = QPainterPath(QPointF(50, 32))
        d.lineTo(QPointF(50, 60))
        det.append(d)
    return body.simplified(), det


def paint_vector(p: QPainter, rect: QRectF, piece: chess.Piece):
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    k = min(rect.width(), rect.height()) / 100.0
    p.translate(rect.center().x() - 50 * k, rect.center().y() - 50 * k)
    p.scale(k, k)
    white = piece.color == chess.WHITE
    fill, line = (QColor("#fbfbfb"), QColor("#2b2a28")) if white else (QColor("#5b5957"), QColor("#1f1e1c"))
    body, det = _piece_paths(piece.piece_type)
    pen = QPen(line, 3.4)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(QBrush(fill))
    p.drawPath(body)
    pen2 = QPen(line, 2.6)
    pen2.setCapStyle(Qt.RoundCap)
    p.setPen(pen2)
    p.setBrush(Qt.NoBrush)
    for d in det:
        p.drawPath(d)
    if piece.piece_type == chess.KNIGHT:
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(line))
        p.drawEllipse(QPointF(52, 33), 2.6, 2.6)
    p.restore()


# ================================================================================================ the set the UI uses
class PieceSet:
    def __init__(self):
        self._sprites: dict[str, QPixmap] = {}
        self._cache: dict[tuple[str, int], QPixmap] = {}
        self.reload()

    def reload(self):
        self._sprites = {}
        bm, cm = _meta(BUNDLED_DIR), _meta(SPRITE_DIR)
        for k in ALL_KEYS:
            cands = []
            for folder, meta in ((BUNDLED_DIR, bm), (SPRITE_DIR, cm)):
                path = os.path.join(folder, k + ".png")
                if os.path.exists(path):
                    cands.append((meta.get(k, 1), folder is SPRITE_DIR, path))  # bigger source wins, a tie goes to the user's own screen
            for _, _, path in sorted(cands, reverse=True):
                img = QImage(path)
                if not img.isNull():
                    self._sprites[k] = QPixmap.fromImage(img.convertToFormat(QImage.Format_ARGB32))
                    break
        self._cache.clear()

    @property
    def complete(self) -> bool:
        return len(self._sprites) == len(ALL_KEYS)

    def pixmap(self, piece: chess.Piece, size: int, dpr: float = 1.0) -> QPixmap:
        name = sprite_name(piece.color, piece.piece_type)
        ck = (name, int(size * dpr))
        pm = self._cache.get(ck)
        if pm is not None:
            return pm
        px = max(8, int(size * dpr))
        if name in self._sprites:
            pm = self._sprites[name].scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        else:  # last resort only
            pm = QPixmap(px, px)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            paint_vector(q, QRectF(0, 0, px, px), piece)
            q.end()
        pm.setDevicePixelRatio(dpr)
        self._cache[ck] = pm
        return pm


_SHARED: PieceSet | None = None


def shared() -> PieceSet:
    """The one piece set used by the review board AND the suggestion-highlight preview."""
    global _SHARED
    if _SHARED is None:
        _SHARED = PieceSet()
    return _SHARED


class SpriteCapturer:
    """Cuts sprites from the live screen while the app watches a game, until all twelve are saved. GUI-thread, cheap."""

    def __init__(self, on_new=None):
        self.on_new = on_new or (lambda: None)
        self._last = 0.0
        self._sct = None

    def maybe(self, st: dict, now: float):
        reg, board = st.get("region"), st.get("board")
        if not reg or not board or st.get("status") not in ("mymove", "opponent") or now - self._last < 2.5:
            return
        cell = int(reg[2]) // 8
        have = best_cells()
        # worth a grab only if a piece is missing or this board shows the pieces clearly bigger than what we store
        if len(have) == len(ALL_KEYS) and cell < 1.15 * min(have.values()):
            return
        self._last = now
        try:
            import mss

            if self._sct is None:
                self._sct = mss.mss()
            x, y, size = (int(v) for v in reg)
            shot = self._sct.grab({"left": x, "top": y, "width": size, "height": size})
            img = np.frombuffer(shot.bgra, dtype=np.uint8).reshape(shot.height, shot.width, 4)[..., [2, 1, 0]].copy()
            skip = {k for k, v in have.items() if v * 1.15 > cell}  # keep sprites that are already as good as this board gives
            got = extract_sprites(img, board, bool(st.get("flipped")), skip)
        except Exception:
            self._sct = None
            return
        if got:
            save_sprites(got, cell)
            self.on_new()
