"""Feed realistic (lagging, dragging, junk) frame sequences through reader + tracker and check that the Recorder ends up
with exactly the game that was played. Run: .venv\\Scripts\\python -m tools.history_sim [games] [seed]"""
import os
import random
import sys
import tempfile

os.environ["ALIENBOT_HOME"] = tempfile.mkdtemp(prefix="alienbot_hsim_")
import chess

from alienbot.capture.pieces import PieceReader
from alienbot.capture.tracker import Tracker
from alienbot.history.recorder import Recorder
from tests.render import render
from tools.sim_game import SIZE, frames_for


def one(seed, flipped):
    rng = random.Random(seed)
    saved = []
    rec = Recorder(on_saved=saved.append)
    rd, tr = PieceReader(), Tracker()
    tr.reader = rd
    b, me, hl, t = chess.Board(), (chess.BLACK if flipped else chess.WHITE), (), 0.0

    def push(frame):
        nonlocal t
        t += 0.1
        st = tr.update(rd.read(frame))
        if st.board is not None and st.synced:
            rec.feed({"status": "mymove" if st.my_turn else "opponent", "fen": st.board.fen(), "board": st.board.board_fen(),
                      "my_color": st.my_color, "flipped": flipped}, t)

    for _ in range(4):
        push(render(b, SIZE, flipped))
    ply = 0
    while ply < 70 and not b.is_game_over():
        k = rng.choice([1] * 8 + [2, 3])
        frames = []
        for i in range(k):
            if b.is_game_over():
                break
            mv = rng.choice(list(b.legal_moves))
            if k == 1:
                fr, b2 = frames_for(b, mv, b.turn == me, flipped, hl)
                frames += fr
            else:
                b2 = b.copy()
                b2.push(mv)
            hl = (mv.from_square, mv.to_square)
            b = b2
            ply += 1
        for f in frames:
            push(f)
        for _ in range(6):
            push(render(b, SIZE, flipped, highlight=hl))
    rec.flush(t + 1)
    return b, saved


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    bad = 0
    for i in range(n):
        flipped = bool(i % 2)
        truth, saved = one(seed + i, flipped)
        if len(saved) != 1:
            print(f"game {i}: saved {len(saved)} records (want 1)")
            bad += 1
            continue
        end = chess.Board(saved[0].start_fen)
        for u in saved[0].moves:
            end.push_uci(u)
        ok = end.board_fen() == truth.board_fen() and len(saved[0].moves) == len(truth.move_stack)
        print(f"game {i} flipped={flipped}: recorded {len(saved[0].moves)}/{len(truth.move_stack)} plies, final position {'OK' if end.board_fen() == truth.board_fen() else 'WRONG'}, mine={saved[0].my_color}, result={saved[0].result}")
        bad += 0 if ok else 1
    print("failures:", bad)
    return bad


if __name__ == "__main__":
    sys.exit(main())
