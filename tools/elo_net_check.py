r"""Neural net: do different Elo buckets give different policies?  .venv\Scripts\python tools\elo_net_check.py [model.pt]"""
import sys
import numpy as np
from alienbot.engine.infer import Brain
from tools.elo_check import positions

br = Brain(sys.argv[1] if len(sys.argv) > 1 else None)
pos = positions(150, seed=11)
elos = list(range(600, 2900, 200))
top = {e: [int(br.probs(b, e).argmax()) for b in pos] for e in elos}
ent = {e: float(np.mean([-(p * np.log(p + 1e-12)).sum() for p in (br.probs(b, e) for b in pos)])) for e in elos}
print("buckets in model:", br.model.buckets)
for e in elos:
    print(e, "entropy %.2f" % ent[e], "top-move differs from 1600: %3.0f%%" % (np.mean([a != b for a, b in zip(top[e], top[1600])]) * 100))
print("600 vs 2000 differ: %.0f%%" % (np.mean([a != b for a, b in zip(top[600], top[2000])]) * 100))
