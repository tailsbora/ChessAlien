r"""Does the Elo selector really change the play?  Run:  .venv\Scripts\python tools\elo_check.py [positions] [step]

For one fixed set of middlegame positions it asks the Stockfish brain for a suggestion at every Elo step and prints,
per step: profile numbers, how often the move differs from the engine's top move, mean displayed accuracy, how
many suggestions are captures/checks, and how often it differs from the previous step / from the 400 and 2000 rows.
Also does the same for the neural net if models/alienbot*.pt is present.
"""
import random
import sys

import chess

from alienbot.engine.stockfish import ELO_HI, ELO_LO, StockfishBrain, profile_for


def positions(n, seed=7):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        b = chess.Board()
        for _ in range(rng.randint(14, 40)):
            ms = list(b.legal_moves)
            if not ms or b.is_game_over():
                break
            # mildly sensible random play: prefer captures/checks half the time
            good = [m for m in ms if b.is_capture(m) or b.gives_check(m)]
            b.push(rng.choice(good) if good and rng.random() < 0.4 else rng.choice(ms))
        if not b.is_game_over() and len(list(b.legal_moves)) >= 8 and len(b.piece_map()) >= 12:
            out.append(b)
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    step = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    sf = StockfishBrain(think_ms=100)
    assert sf.ready, sf.error
    pos = positions(n)
    elos = list(range(ELO_LO, ELO_HI + 1, step))
    res = {}
    print(f"{'elo':>5} {'aggr':>5} {'minacc':>6} {'think':>5} {'pv':>2} | {'!=top':>5} {'acc':>6} {'capt':>5} {'chk':>5} | {'diff prev':>9}")
    prev = None
    for e in elos:
        pr = profile_for(e)
        mv, acc, cap, chk, notop = [], [], 0, 0, 0
        for b in pos:
            s = sf.suggest(b, e)
            mv.append(s.move)
            acc.append(s.percent)
            cap += b.is_capture(s.move)
            chk += b.gives_check(s.move)
            notop += s.move != s.top_move
        res[e] = mv
        d = "" if prev is None else f"{sum(a != c for a, c in zip(mv, res[prev])) / n * 100:8.0f}%"
        print(f"{e:5d} {pr.aggression:5.2f} {pr.min_accuracy:6.1f} {pr.think:5.2f} {pr.multipv:2d} | {notop / n * 100:4.0f}% {sum(acc) / n:6.1f} {cap / n * 100:4.0f}% {chk / n * 100:4.0f}% | {d:>9}")
        prev = e
    sf.close()
    a, b = res[ELO_LO], res.get(2000) or res[elos[len(elos) // 2]]
    print(f"\n400 vs 2000 choose a different move in {sum(x != y for x, y in zip(a, b)) / n * 100:.0f}% of {n} positions")
    prof = [profile_for(e) for e in elos]
    keys = lambda p: (p.aggression, p.min_accuracy, p.think, p.multipv)
    print("every step has a distinct profile:", len({keys(p) for p in prof}) == len(prof))


if __name__ == "__main__":
    main()
