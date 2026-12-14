"""Turn a Lichess monthly .pgn.zst dump into a compact training set.

Usage:
    python -m alienbot.train.prepare data/lichess_2016-01.pgn.zst --per-bucket 120000 --out data/train.npz

Each sample = position (bitboards, side-to-move perspective), the human's move, and the mover's elo bucket.
A game contributes positions for a player only if that player's rating rounds to a bucket in 400..1800 and both
players are within 200 points of each other. Bullet games are skipped.
"""
from __future__ import annotations

import argparse
import io
import multiprocessing as mp
import random
import re
import sys
import time

import chess
import numpy as np
import zstandard

from alienbot.engine.encode import ELO_BUCKETS, ELO_MAX, ELO_MIN, elo_to_bucket, encode_board, move_index

_TAG = re.compile(r'^\[(\w+) "(.*)"\]$')
SAMPLE_P = 0.35  # probability of keeping a given eligible position
SKIP_PLIES = 0


def iter_games(stream):
    """Yield (headers dict, movetext str) from a text stream of PGN."""
    headers: dict[str, str] = {}
    movetext: list[str] = []
    for line in stream:
        line = line.rstrip("\n")
        if line.startswith("["):
            if movetext:  # new game began
                yield headers, " ".join(movetext)
                headers, movetext = {}, []
            m = _TAG.match(line)
            if m:
                headers[m.group(1)] = m.group(2)
        elif line.strip():
            movetext.append(line)
    if movetext:
        yield headers, " ".join(movetext)


def eligible(h: dict[str, str]):
    try:
        we, be = int(h["WhiteElo"]), int(h["BlackElo"])
    except (KeyError, ValueError):
        return None
    if abs(we - be) > 200:
        return None
    if h.get("Termination", "Normal") != "Normal":
        return None
    tc = h.get("TimeControl", "-")
    if tc == "-":
        return None
    try:
        base = int(tc.split("+")[0])
    except ValueError:
        return None
    if base < 180:
        return None
    if "Variant" in h and h["Variant"] != "Standard":
        return None
    return we, be


_CLEAN = re.compile(r"\{[^}]*\}|\$\d+|\d+\.(\.\.)?")


def process_chunk(args):
    games, quota_open, seed = args
    rng = random.Random(seed)
    rec_bb, rec_fl, rec_ep, rec_mv, rec_b = [], [], [], [], []
    for h, mt in games:
        elos = eligible(h)
        if elos is None:
            continue
        buckets = {chess.WHITE: elo_to_bucket(elos[0]), chess.BLACK: elo_to_bucket(elos[1])}
        raw = {chess.WHITE: elos[0], chess.BLACK: elos[1]}
        board = chess.Board()
        toks = _CLEAN.sub(" ", mt).split()
        ply = 0
        for tok in toks:
            if tok in ("1-0", "0-1", "1/2-1/2", "*"):
                break
            try:
                mv = board.parse_san(tok)
            except ValueError:
                break
            us = board.turn
            b = buckets[us]
            if (
                ply >= SKIP_PLIES
                and ELO_MIN - 50 <= raw[us] < ELO_MAX + 50
                and quota_open[b]
                and rng.random() < SAMPLE_P
            ):
                bbs, fl, ep = encode_board(board)
                rec_bb.append(bbs)
                rec_fl.append(fl)
                rec_ep.append(ep)
                rec_mv.append(move_index(mv, us))
                rec_b.append(b)
            board.push(mv)
            ply += 1
    if not rec_b:
        return None
    return (
        np.stack(rec_bb),
        np.array(rec_fl, np.uint8),
        np.array(rec_ep, np.int8),
        np.array(rec_mv, np.int16),
        np.array(rec_b, np.int8),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="+")
    ap.add_argument("--out", default="data/train.npz")
    ap.add_argument("--per-bucket", type=int, default=120000)
    ap.add_argument("--workers", type=int, default=max(1, mp.cpu_count() - 1))
    ap.add_argument("--chunk", type=int, default=400)
    ap.add_argument("--max-games", type=int, default=0)
    a = ap.parse_args()

    counts = np.zeros(ELO_BUCKETS, dtype=np.int64)
    parts = [[] for _ in range(5)]
    t0 = time.time()
    games_seen = 0
    games_ok = 0

    def chunks():
        nonlocal games_seen, games_ok
        seed = 0
        for src in a.src:
            dctx = zstandard.ZstdDecompressor()
            with open(src, "rb") as fh, dctx.stream_reader(fh) as rd:
                text = io.TextIOWrapper(rd, encoding="utf-8", errors="replace")
                buf = []
                try:
                    for h, mt in iter_games(text):
                        games_seen += 1
                        el = eligible(h)
                        if el is None or max(el) < ELO_MIN - 50:
                            continue
                        games_ok += 1
                        buf.append((h, mt))
                        if len(buf) >= a.chunk:
                            seed += 1
                            yield (buf, (counts < a.per_bucket).copy(), seed)
                            buf = []
                            if (counts >= a.per_bucket).all() or (a.max_games and games_seen >= a.max_games):
                                return
                except zstandard.ZstdError:
                    print(f"(stream ended: truncated file {src})", flush=True)
                if buf:
                    seed += 1
                    yield (buf, (counts < a.per_bucket).copy(), seed)
            print(f"== finished {src}", flush=True)

    from collections import deque

    def absorb(res):
        nonlocal last
        if res is None:
            return
        bb, fl, ep, mv, bk = res
        keep = counts[bk] < a.per_bucket
        if not keep.any():
            return
        for p, arr in zip(parts, (bb, fl, ep, mv, bk)):
            p.append(arr[keep])
        np.add.at(counts, bk[keep], 1)
        if time.time() - last > 10:
            last = time.time()
            print(
                f"[{last - t0:6.0f}s] games seen {games_seen:,} ok {games_ok:,} | "
                f"total {counts.sum():,} | min bucket {counts.min():,}",
                flush=True,
            )

    last = 0.0
    with mp.Pool(a.workers) as pool:
        pending = deque()
        for task in chunks():
            pending.append(pool.apply_async(process_chunk, (task,)))
            while len(pending) >= a.workers * 3:
                absorb(pending.popleft().get())
        while pending:
            absorb(pending.popleft().get())
    arrs = [np.concatenate(p) for p in parts]
    order = np.random.default_rng(0).permutation(len(arrs[3]))
    arrs = [x[order] for x in arrs]
    np.savez(a.out, bb=arrs[0], fl=arrs[1], ep=arrs[2], mv=arrs[3], bk=arrs[4])
    print("per-bucket counts:", dict(zip(range(ELO_MIN, ELO_MAX + 100, 100), np.bincount(arrs[4], minlength=ELO_BUCKETS).tolist())))
    print(f"saved {len(arrs[3]):,} samples to {a.out} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    mp.freeze_support()
    main()
