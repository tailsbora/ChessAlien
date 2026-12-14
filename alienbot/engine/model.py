"""Small residual policy network conditioned on elo (FiLM)."""
from __future__ import annotations

import torch
from torch import nn

from .encode import N_MOVES, N_PLANES


class FiLMBlock(nn.Module):
    def __init__(self, ch: int, cond: int):
        super().__init__()
        self.c1 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
        self.b1 = nn.BatchNorm2d(ch)
        self.c2 = nn.Conv2d(ch, ch, 3, padding=1, bias=False)
        self.b2 = nn.BatchNorm2d(ch, affine=False)
        self.film = nn.Linear(cond, ch * 2)

    def forward(self, x, e):
        h = torch.relu(self.b1(self.c1(x)))
        h = self.b2(self.c2(h))
        g, b = self.film(e).chunk(2, dim=1)
        h = h * (1 + g[:, :, None, None]) + b[:, :, None, None]
        return torch.relu(x + h)


class AlienNet(nn.Module):
    def __init__(self, ch: int = 64, blocks: int = 5, cond: int = 32, buckets: int = 15):
        super().__init__()
        self.ch, self.blocks_n, self.cond, self.buckets = ch, blocks, cond, buckets
        self.elo = nn.Embedding(buckets, cond)
        self.stem = nn.Sequential(nn.Conv2d(N_PLANES, ch, 3, padding=1, bias=False), nn.BatchNorm2d(ch), nn.ReLU())
        self.blocks = nn.ModuleList(FiLMBlock(ch, cond) for _ in range(blocks))
        self.head_conv = nn.Sequential(nn.Conv2d(ch, 32, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU())
        self.head_fc = nn.Linear(32 * 64 + cond, N_MOVES)

    def forward(self, x, elo_bucket):
        e = self.elo(elo_bucket)
        h = self.stem(x)
        for blk in self.blocks:
            h = blk(h, e)
        h = self.head_conv(h).flatten(1)
        return self.head_fc(torch.cat([h, e], dim=1))

    def config(self) -> dict:
        return {"ch": self.ch, "blocks": self.blocks_n, "cond": self.cond, "buckets": self.buckets}
