"""Render a python-chess board to an RGB image (synthetic 'screen' for tests)."""
import chess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

GL = {chess.KING: "\u265a", chess.QUEEN: "\u265b", chess.ROOK: "\u265c", chess.BISHOP: "\u265d", chess.KNIGHT: "\u265e", chess.PAWN: "\u265f"}
_font = {}


def render(board: chess.Board, size=512, flipped=False, light=(238, 238, 210), dark=(118, 150, 86), highlight=(), hl=(246, 246, 105), dots=(), shapes=False, wfill=(250, 250, 250), bfill=(45, 45, 45), lifted=(), hover=None):
    c = size // 8
    im = Image.new("RGB", (size, size))
    d = ImageDraw.Draw(im)
    f = _font.setdefault(c, ImageFont.truetype(r"C:\Windows\Fonts\seguisym.ttf", int(c * 0.85)))
    for sq in chess.SQUARES:
        file, rank = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - file, rank) if flipped else (file, 7 - rank)
        base = light if (file + rank) % 2 == 1 else dark
        if sq in highlight:
            base = tuple((np.array(base) * 0.5 + np.array(hl) * 0.5).astype(int))
        d.rectangle([col * c, row * c, (col + 1) * c - 1, (row + 1) * c - 1], fill=base)
        p = board.piece_at(sq)
        if p and sq in lifted:
            p = None
        if p and shapes:
            _shape(d, p, col * c, row * c, c, wfill, bfill)
        elif p:
            ch = GL[p.piece_type]
            bb = d.textbbox((0, 0), ch, font=f)
            w, h = bb[2] - bb[0], bb[3] - bb[1]
            x = col * c + (c - w) / 2 - bb[0]
            y = row * c + (c - h) / 2 - bb[1]
            fill = wfill if p.color == chess.WHITE else bfill
            d.text((x, y), ch, font=f, fill=fill, stroke_width=2, stroke_fill=(0, 0, 0))
    if hover is not None:  # a dragged piece drawn over another square: (square, chess.Piece)
        sq, pc = hover[0], hover[1]
        dx = hover[2] * c if len(hover) > 2 else 0
        file, rank = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - file, rank) if flipped else (file, 7 - rank)
        d = ImageDraw.Draw(im)
        if shapes:
            _shape(d, pc, col * c + dx, row * c, c, wfill, bfill)
        else:
            ch = GL[pc.piece_type]
            bb = d.textbbox((0, 0), ch, font=f)
            d.text((col * c + dx + (c - (bb[2] - bb[0])) / 2 - bb[0], row * c + (c - (bb[3] - bb[1])) / 2 - bb[1]), ch, font=f,
                   fill=wfill if pc.color == chess.WHITE else bfill, stroke_width=2, stroke_fill=(0, 0, 0))
    for sq in dots:  # chess.com style legal-move hints: translucent dark circles
        file, rank = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - file, rank) if flipped else (file, 7 - rank)
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(ov).ellipse([col * c + c * 0.34, row * c + c * 0.34, col * c + c * 0.66, row * c + c * 0.66], fill=(0, 0, 0, 45))
        im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    return np.array(im)


def _shape(d, p, x, y, c, wfill, bfill):
    """Arbitrary 'artwork': every piece type is a different geometric object (tests that types are learned, not assumed)."""
    import math

    fill = wfill if p.color == chess.WHITE else bfill
    cx, cy = x + c / 2, y + c / 2
    r = c * 0.34
    t = p.piece_type
    if t == chess.PAWN:
        pts = [(cx + c * 0.2 * math.cos(a / 8 * 2 * math.pi), cy + c * 0.2 * math.sin(a / 8 * 2 * math.pi)) for a in range(8)]
        d.polygon(pts, fill=fill, outline=(0, 0, 0))
    elif t == chess.KNIGHT:
        d.polygon([(cx - r, cy + r), (cx + r, cy + r), (cx, cy - r)], fill=fill, outline=(0, 0, 0))
    elif t == chess.BISHOP:
        d.polygon([(cx, cy - r * 1.15), (cx + r * 0.7, cy), (cx, cy + r * 1.15), (cx - r * 0.7, cy)], fill=fill, outline=(0, 0, 0))
    elif t == chess.ROOK:
        d.rectangle([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=(0, 0, 0))
    elif t == chess.QUEEN:
        pts = []
        for i in range(10):
            rr = r * 1.1 if i % 2 == 0 else r * 0.5
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=fill, outline=(0, 0, 0))
    else:
        w = r * 0.38
        d.polygon([(cx - w, cy - r * 1.1), (cx + w, cy - r * 1.1), (cx + w, cy - w), (cx + r, cy - w), (cx + r, cy + w), (cx + w, cy + w),
                   (cx + w, cy + r * 1.1), (cx - w, cy + r * 1.1), (cx - w, cy + w), (cx - r, cy + w), (cx - r, cy - w), (cx - w, cy - w)],
                  fill=fill, outline=(0, 0, 0))
