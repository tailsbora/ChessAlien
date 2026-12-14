"""Inference: pick a human-like move for a given elo and report how 'best' it is."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass

import chess
import numpy as np

try:  # the human-like net is optional: Stockfish alone needs no PyTorch
    import torch
    from .model import AlienNet
except ImportError:  # pragma: no cover
    torch = None
    AlienNet = None

from .encode import board_planes, elo_to_bucket, index_move, legal_index_mask, move_index

DEFAULT_WEIGHTS = os.path.join(os.path.dirname(__file__), "..", "..", "models", "alienbot.pt")


@dataclass
class Suggestion:
    move: chess.Move
    percent: float  # p(move) / p(top move) * 100
    top_move: chess.Move
    prob: float
    eval: str = ""


class Brain:
    def __init__(self, path: str | None = None):
        path = os.path.abspath(path or os.environ.get("ALIENBOT_MODEL") or DEFAULT_WEIGHTS)
        self.path = path
        self.model: AlienNet | None = None
        self.info: dict = {}
        if torch is not None and os.path.exists(path):
            ck = torch.load(path, map_location="cpu", weights_only=False)
            self.model = AlienNet(**ck["config"])
            self.model.load_state_dict(ck["state"])
            self.model.eval()
            self.info = ck.get("info", {})
        if torch is not None:
            torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))

    @property
    def ready(self) -> bool:
        return self.model is not None

    def _temperature(self, bucket: int, humanize: float = 1.0) -> float:
        """Buckets below the lowest one with real training data get extra randomness (weaker play)."""
        lowest = int(self.info.get("lowest_trained_bucket", 0))
        return 1.0 + 0.35 * humanize * max(0, lowest - bucket)

    def probs(self, board: chess.Board, elo: int) -> np.ndarray:
        """Policy over 4096 move indices, illegal moves zeroed, summing to 1."""
        assert self.model is not None
        b = min(elo_to_bucket(elo), self.model.buckets - 1)  # v1 nets stop at 1800
        x = torch.from_numpy(board_planes(board))
        with torch.no_grad():
            logits = self.model(x, torch.tensor([b]))[0].numpy().astype(np.float64)
        mask = legal_index_mask(board)
        logits = np.where(mask, logits, -1e9)
        logits -= logits.max()
        p = np.exp(logits) * mask
        return p / p.sum()

    def suggest(self, board: chess.Board, elo: int, humanize: float = 1.0) -> Suggestion | None:
        if self.model is None or board.is_game_over():
            return None
        p = self.probs(board, elo)
        b = min(elo_to_bucket(elo), self.model.buckets - 1)
        T = self._temperature(b, humanize)
        q = p ** (1.0 / T)
        q /= q.sum()
        # deterministic per (position, elo) so the suggestion doesn't flicker between frames
        seed = int.from_bytes(hashlib.blake2b(f"{board.fen()}|{b}".encode(), digest_size=8).digest(), "little")
        rng = np.random.default_rng(seed)
        idx = int(rng.choice(len(q), p=q))
        top = int(p.argmax())
        return Suggestion(
            move=index_move(idx, board),
            percent=float(p[idx] / p[top] * 100.0),
            top_move=index_move(top, board),
            prob=float(p[idx]),
        )
