"""Board <-> tensor encoding shared by training and inference.

Everything is expressed from the side-to-move perspective: when black is to move the board is
mirrored vertically and colours swapped, so the network always sees "us" moving up the board.
Move index = from_sq * 64 + to_sq in that oriented frame (promotions always queen).
"""
from __future__ import annotations

import chess
import numpy as np

ELO_MIN, ELO_MAX, ELO_STEP = 400, 2800, 100
ELO_BUCKETS = (ELO_MAX - ELO_MIN) // ELO_STEP + 1  # 25 (v1 checkpoints have 15; their config says so)
N_PLANES = 18
N_MOVES = 4096

_PIECES = (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)


def elo_to_bucket(elo: float) -> int:
    b = int(round((elo - ELO_MIN) / ELO_STEP))
    return max(0, min(ELO_BUCKETS - 1, b))


def bucket_to_elo(b: int) -> int:
    return ELO_MIN + b * ELO_STEP


def _flip(sq: int) -> int:
    return sq ^ 56


def encode_board(board: chess.Board) -> tuple[np.ndarray, int, int]:
    """Return (bitboards[12] uint64, flags uint8, ep int8) from side-to-move perspective.

    flags bits: 0 own K-side castle, 1 own Q-side, 2 opp K-side, 3 opp Q-side.
    ep = oriented en-passant target square or -1.
    """
    us = board.turn
    them = not us
    bbs = np.zeros(12, dtype=np.uint64)
    for i, pt in enumerate(_PIECES):
        for k, color in enumerate((us, them)):
            bb = int(board.pieces(pt, color))
            if us == chess.BLACK:
                bb = _bswap(bb)
            bbs[k * 6 + i] = bb
    flags = 0
    if board.has_kingside_castling_rights(us):
        flags |= 1
    if board.has_queenside_castling_rights(us):
        flags |= 2
    if board.has_kingside_castling_rights(them):
        flags |= 4
    if board.has_queenside_castling_rights(them):
        flags |= 8
    ep = -1
    if board.ep_square is not None:
        ep = _flip(board.ep_square) if us == chess.BLACK else board.ep_square
    return bbs, flags, ep


def _bswap(x: int) -> int:
    """Reverse byte order of a 64-bit int (vertical flip of a bitboard)."""
    return int.from_bytes(x.to_bytes(8, "little"), "big")


def move_index(move: chess.Move, turn: bool) -> int:
    f, t = move.from_square, move.to_square
    if turn == chess.BLACK:
        f, t = _flip(f), _flip(t)
    return f * 64 + t


def index_move(idx: int, board: chess.Board) -> chess.Move:
    f, t = divmod(idx, 64)
    if board.turn == chess.BLACK:
        f, t = _flip(f), _flip(t)
    mv = chess.Move(f, t)
    p = board.piece_at(f)
    if p is not None and p.piece_type == chess.PAWN and chess.square_rank(t) in (0, 7):
        mv.promotion = chess.QUEEN
    return mv


def legal_index_mask(board: chess.Board) -> np.ndarray:
    mask = np.zeros(N_MOVES, dtype=bool)
    for mv in board.legal_moves:
        mask[move_index(mv, board.turn)] = True
    return mask


_BITS = np.arange(64, dtype=np.uint64)


def planes_from_bitboards(bbs: np.ndarray, flags: np.ndarray, ep: np.ndarray) -> np.ndarray:
    """Batch decode: bbs [N,12] uint64, flags [N] uint8, ep [N] int8 -> float32 [N,18,8,8]."""
    n = bbs.shape[0]
    out = np.zeros((n, N_PLANES, 64), dtype=np.float32)
    bits = ((bbs[:, :, None] >> _BITS[None, None, :]) & np.uint64(1)).astype(np.float32)
    out[:, :12] = bits
    for k in range(4):
        out[:, 12 + k] = ((flags >> k) & 1).astype(np.float32)[:, None]
    has_ep = ep >= 0
    if has_ep.any():
        idx = np.nonzero(has_ep)[0]
        out[idx, 16, ep[idx].astype(np.int64)] = 1.0
    out[:, 17] = 1.0
    return out.reshape(n, N_PLANES, 8, 8)


def board_planes(board: chess.Board) -> np.ndarray:
    bbs, flags, ep = encode_board(board)
    return planes_from_bitboards(bbs[None], np.array([flags], np.uint8), np.array([ep], np.int8))
