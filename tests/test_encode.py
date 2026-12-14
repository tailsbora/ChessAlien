import chess, numpy as np
from alienbot.engine.encode import board_planes, encode_board, index_move, move_index, legal_index_mask, elo_to_bucket, bucket_to_elo

def test_roundtrip_all_legal_moves_both_colors():
    b = chess.Board("r3k2r/pppq1ppp/2n2n2/3pp3/3PP3/2N2N2/PPPQ1PPP/R3K2R w KQkq - 0 1")
    for _ in range(2):
        for mv in b.legal_moves:
            assert index_move(move_index(mv, b.turn), b) == mv
        b.push_san("Qd3" if b.turn else "Qd6")

def test_mirror_symmetry():
    w = chess.Board()
    b = chess.Board(); b.push_san("e4")  # black to move, mirrored start-ish
    pw = board_planes(w)[0]
    # own pawns plane (0) for black to move == white's start pawns row (rank index 1)
    pb = board_planes(b)[0]
    assert pb[0, 1].sum() == 8 and pw[0, 1].sum() == 8
    assert pb[6].sum() == 8 - 0  # opp pawns plane (6): white pawns, one moved to e4 -> row 3 mirrored to rank 4
    assert pb[6, 4, 4] == 1  # e4 white pawn seen from black: rank index 3 -> flipped 4, file e = 4

def test_mask_counts():
    b = chess.Board()
    assert legal_index_mask(b).sum() == 20

def test_elo_buckets():
    assert elo_to_bucket(400) == 0 and elo_to_bucket(1800) == 14 and elo_to_bucket(1249) == 8 and bucket_to_elo(8) == 1200
