import chess, numpy as np
from alienbot.engine.infer import Brain
br = Brain()
print("lowest trained bucket:", br.info.get("lowest_trained_bucket"))
def top(board, elo, n=4):
    p = br.probs(board, elo)
    idx = np.argsort(-p)[:n]
    from alienbot.engine.encode import index_move
    return [(board.san(index_move(int(i), board)), round(float(p[i]), 2)) for i in idx]
for elo in (600, 1200, 1800):
    print(elo, "start:", top(chess.Board(), elo))
b = chess.Board(); b.push_san("e4")
for elo in (600, 1200, 1800):
    print(elo, "after 1.e4:", top(b, elo))
# mate in one: back-rank
m1 = chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
for elo in (600, 1200, 1800):
    print(elo, "Ra8# position:", top(m1, elo, 3))
# hanging queen capture
q = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/3PP2q/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 1")
for elo in (600, 1200, 1800):
    print(elo, "Nxh4:", top(q, elo, 3))
# sampled move percent by elo from start+e4 e5 position
b2 = chess.Board(); [b2.push_san(s) for s in ("e4", "e5", "Nf3", "Nc6")]
for elo in (400, 800, 1200, 1800):
    s = br.suggest(b2, elo); print(elo, b2.san(s.move), f"{s.percent:.0f}%")
