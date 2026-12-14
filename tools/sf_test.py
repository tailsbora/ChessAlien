import time, chess
from alienbot.engine.stockfish import StockfishBrain, find_stockfish
print(find_stockfish())
sf = StockfishBrain(think_ms=500); print("ready", sf.ready, sf.error)
tests = {"start": chess.Board(), "mate1": chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"),
         "free queen": chess.Board("rnb1kbnr/pppp1ppp/8/4p3/3PP2q/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 1")}
for name, b in tests.items():
    for opp in (400, 1800):
        t = time.time(); s = sf.suggest(b, opp)
        print(name, opp, b.san(s.move), f"{s.percent:.0f}%", f"{time.time()-t:.2f}s")
sf.close()
