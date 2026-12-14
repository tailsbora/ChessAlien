"""Train the elo-conditioned policy network on data/train.npz (CPU friendly).

    python -m alienbot.train.train --data data/train.npz --epochs 3 --out models/alienbot.pt
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import torch
import torch.nn.functional as F

from alienbot.engine.encode import ELO_BUCKETS, planes_from_bitboards
from alienbot.engine.model import AlienNet


def batches(d, idx, bs):
    for i in range(0, len(idx) - bs + 1, bs):
        sl = np.sort(idx[i : i + bs])
        x = torch.from_numpy(planes_from_bitboards(d["bb"][sl], d["fl"][sl], d["ep"][sl]))
        yield x, torch.from_numpy(d["bk"][sl].astype(np.int64)), torch.from_numpy(d["mv"][sl].astype(np.int64))


def evaluate(model, d, idx, bs=1024):
    model.eval()
    hit = np.zeros(ELO_BUCKETS)
    tot = np.zeros(ELO_BUCKETS)
    loss_sum, n = 0.0, 0
    with torch.no_grad():
        for x, b, y in batches(d, idx, bs):
            lg = model(x, b)
            loss_sum += F.cross_entropy(lg, y, reduction="sum").item()
            n += len(y)
            ok = (lg.argmax(1) == y).numpy()
            np.add.at(hit, b.numpy(), ok)
            np.add.at(tot, b.numpy(), 1)
    model.train()
    return loss_sum / max(n, 1), hit.sum() / max(tot.sum(), 1), hit / np.maximum(tot, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/train.npz")
    ap.add_argument("--out", default="models/alienbot_v2.pt")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--bs", type=int, default=512)
    ap.add_argument("--lr", type=float, default=3e-3)
    ap.add_argument("--ch", type=int, default=64)
    ap.add_argument("--blocks", type=int, default=5)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="use only first N samples (debug)")
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)

    d = dict(np.load(a.data))
    n = len(d["mv"])
    cnt = np.bincount(d["bk"], minlength=ELO_BUCKETS)
    INFO["lowest_trained_bucket"] = int(np.nonzero(cnt >= 20000)[0].min())
    INFO["bucket_counts"] = cnt.tolist()
    if a.limit:
        n = min(n, a.limit)
    n_val = min(20000, n // 20)
    val_idx = np.arange(n_val)
    tr_idx_all = np.arange(n_val, n)
    print(f"{n:,} samples ({len(tr_idx_all):,} train / {n_val:,} val), threads={torch.get_num_threads()}", flush=True)

    model = AlienNet(a.ch, a.blocks, buckets=ELO_BUCKETS)
    print("params:", sum(p.numel() for p in model.parameters()), flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
    steps_per_epoch = len(tr_idx_all) // a.bs
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=a.lr, total_steps=steps_per_epoch * a.epochs, pct_start=0.15)
    rng = np.random.default_rng(1)
    t0 = time.time()
    step = 0
    for ep in range(a.epochs):
        idx = rng.permutation(tr_idx_all)
        run_loss = 0.0
        for x, b, y in batches(d, idx, a.bs):
            loss = F.cross_entropy(model(x, b), y, label_smoothing=0.02)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            step += 1
            run_loss += loss.item()
            if step % 100 == 0:
                el = time.time() - t0
                print(
                    f"ep {ep + 1} step {step}/{steps_per_epoch * a.epochs} loss {run_loss / 100:.3f} "
                    f"{step * a.bs / el:.0f} pos/s  elapsed {el / 60:.1f}m",
                    flush=True,
                )
                run_loss = 0.0
            if step % 2000 == 0:
                _save(model, a)
        vl, vacc, per = evaluate(model, d, val_idx)
        print(f"== epoch {ep + 1}: val loss {vl:.3f} top1 {vacc:.3f}", flush=True)
        print("   per-bucket top1:", " ".join(f"{x:.2f}" for x in per), flush=True)
        _save(model, a)
    print("done", flush=True)


def _save(model, a):
    torch.save({"state": model.state_dict(), "config": model.config(), "info": INFO}, a.out)


INFO: dict = {}


if __name__ == "__main__":
    main()
