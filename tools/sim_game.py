"""Stress the tracker with realistic, nasty frame sequences and count how long it stays wrong / stuck.

Per ply the "screen" shows: (opponent) a sliding piece, then the settled position (own move: lifted piece + hint dots,
dragged piece, then settled); occasionally the page lags / freezes and several plies appear at once; occasionally a
junk frame (board scrolled / tooltip) shows. After every settled frame we require synced + correct board within
SETTLE frames. Run: .venv\\Scripts\\python -m tools.sim_game [games] [seed]
"""
import random
import sys
import time

import chess

from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from tests.render import render

SIZE = 360
VERBOSE = True
SETTLE = 6  # frames allowed from "position stable on screen" to "tracker agrees"


def frames_for(board_before, mv, mine, flipped, hl_prev):
    """Frames the screen shows while `mv` is played (list of rgb arrays)."""
    b2 = board_before.copy()
    b2.push(mv)
    out = []
    pc = board_before.piece_at(mv.from_square)
    if mine:
        out.append(render(board_before, SIZE, flipped, lifted=(mv.from_square,), dots=[m.to_square for m in board_before.legal_moves if m.from_square == mv.from_square], highlight=hl_prev))
        out.append(render(board_before, SIZE, flipped, lifted=(mv.from_square,), hover=(mv.to_square, pc, 0.25), highlight=hl_prev))
    else:
        out.append(render(board_before, SIZE, flipped, lifted=(mv.from_square,), hover=(mv.from_square, pc, 0.5), highlight=hl_prev))
        out.append(render(board_before, SIZE, flipped, lifted=(mv.from_square,), hover=(mv.to_square, pc, -0.4), highlight=hl_prev))
    return out, b2


def run_game(seed, flipped, lag_p=0.12, junk_p=0.05):
    rng = random.Random(seed)
    rd = PieceReader()
    tr = Tracker(rd)
    b = chess.Board()
    me = chess.BLACK if flipped else chess.WHITE
    hl = ()
    stats = {"plies": 0, "bad": 0, "stuck_frames": 0, "worst": 0, "resync": 0}
    st = None
    for _ in range(3):
        st = tr.update(rd.read(render(b, SIZE, flipped)))
    if st.board is None or st.board.board_fen() != b.board_fen():
        stats["bad"] += 1
        return stats
    ply = 0
    while ply < 90 and not b.is_game_over():
        # lag: several plies appear at once (page froze / network hiccup)
        prev_truth = b.fen(); prev_trk = st.board.fen() if st.board else None
        k = 1
        if rng.random() < lag_p:
            k = rng.choice([2, 3, 4, 5, 6])
        seq_frames = []
        for i in range(k):
            if b.is_game_over():
                break
            legal = list(b.legal_moves)
            mv = rng.choice(legal)
            if i == 0 or k == 1:
                fr, b2 = frames_for(b, mv, b.turn == me, flipped, hl)
                if k == 1:
                    seq_frames += fr
            else:
                b2 = b.copy()
                b2.push(mv)
            hl = (mv.from_square, mv.to_square)
            b = b2
            ply += 1
        stats["plies"] += k
        if rng.random() < junk_p:
            seq_frames.append(render(b, SIZE, flipped)[:, ::-1].copy())  # mirrored garbage frame
        settled = render(b, SIZE, flipped, highlight=hl)
        seq_frames += [settled] * 12
        n_after = 0
        ok_at = None
        for f in seq_frames:
            st = tr.update(rd.read(f))
        # count frames until correct (only once the final position has been on screen)
        n_after = 0
        good = st.board is not None and st.synced and st.board.board_fen() == b.board_fen()
        if not good:
            for _ in range(40):
                n_after += 1
                st = tr.update(rd.read(settled))
                if st.board is not None and st.synced and st.board.board_fen() == b.board_fen():
                    good = True
                    break
        if not good:
            stats["bad"] += 1
            if VERBOSE:
                print("BAD ply", ply, "k", k, "truth", b.fen(), "\n    tracker", st.board.fen() if st.board else None, "synced", st.synced, "turn_known", st.turn_known, "\n    prev truth", prev_truth, "\n    prev trk  ", prev_trk, "\n    tracker moves", [m.uci() for m in (st.board.move_stack if st.board else [])][-4:], "truth moves", [m.uci() for m in b.move_stack][-4:], flush=True)
            # a human would hit rescan: emulate it so the game goes on
            tr.reset()
            for _ in range(4):
                st = tr.update(rd.read(settled))
            if st.board is None or st.board.board_fen() != b.board_fen():
                tr.reset()
                break
        else:
            stats["stuck_frames"] += max(0, n_after)
            stats["worst"] = max(stats["worst"], n_after)
        if st.board is not None and st.board.board_fen() == b.board_fen():
            # tracker may have reconstructed the board from pixels (types ok, history lost): keep the real one for the sim
            pass
    return stats


if __name__ == "__main__":
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    seed0 = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    tot = {"plies": 0, "bad": 0, "stuck_frames": 0, "worst": 0}
    t0 = time.time()
    for g in range(games):
        s = run_game(seed0 + g, flipped=bool(g % 2))
        print(g, s, flush=True)
        for k in ("plies", "bad", "stuck_frames"):
            tot[k] += s[k]
        tot["worst"] = max(tot["worst"], s["worst"])
    print("TOTAL", tot, f"{time.time() - t0:.0f}s")
