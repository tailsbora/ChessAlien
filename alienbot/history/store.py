"""Saved games: one JSON file per game in %APPDATA%/AlienBot/history/, plus the history tab's own small preferences."""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field

import chess

from ..config import APP_DIR

HIST_DIR = os.path.join(APP_DIR, "history")
PREFS_PATH = os.path.join(HIST_DIR, "prefs.json")
START_FEN = chess.STARTING_FEN


@dataclass
class GameRecord:
    id: str
    started: float
    ended: float = 0.0
    start_fen: str = START_FEN
    moves: list = field(default_factory=list)  # UCI strings
    my_color: bool | None = None  # True = the user played white
    result: str = "*"  # "1-0" | "0-1" | "1/2-1/2" | "*" (unknown: resignation / flag fall are not visible on screen)
    opponent: str = ""
    analysis: dict | None = None  # see analysis.py

    # ------------------------------------------------------------------ helpers
    def boards(self) -> list[chess.Board]:
        """Position before the first move, then after every move."""
        b = chess.Board(self.start_fen)
        out = [b.copy()]
        for u in self.moves:
            b.push(chess.Move.from_uci(u))
            out.append(b.copy())
        return out

    def san_list(self) -> list[str]:
        b = chess.Board(self.start_fen)
        out = []
        for u in self.moves:
            mv = chess.Move.from_uci(u)
            out.append(b.san(mv))
            b.push(mv)
        return out

    @property
    def path(self) -> str:
        return os.path.join(HIST_DIR, f"{self.id}.json")

    def save(self):
        os.makedirs(HIST_DIR, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f)
        os.replace(tmp, self.path)

    def delete(self):
        try:
            os.remove(self.path)
        except OSError:
            pass


def new_id(t: float | None = None) -> str:
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t or time.time()))


def load_all() -> list[GameRecord]:
    out = []
    try:
        names = sorted(os.listdir(HIST_DIR), reverse=True)
    except OSError:
        return out
    for n in names:
        if not n.endswith(".json") or n == "prefs.json":
            continue
        try:
            with open(os.path.join(HIST_DIR, n), "r", encoding="utf-8") as f:
                d = json.load(f)
            known = {k: v for k, v in d.items() if k in GameRecord.__dataclass_fields__}
            out.append(GameRecord(**known))
        except (OSError, ValueError, TypeError):
            continue
    out.sort(key=lambda g: g.started, reverse=True)
    return out


# ---------------------------------------------------------------------------------------------- preferences
DEFAULT_PREFS = {"piece_set": "chesscom", "board_theme": "green", "show_arrows": True, "show_badges": True}


def load_prefs() -> dict:
    d = dict(DEFAULT_PREFS)
    try:
        with open(PREFS_PATH, "r", encoding="utf-8") as f:
            d.update({k: v for k, v in json.load(f).items() if k in DEFAULT_PREFS})
    except (OSError, ValueError):
        pass
    return d


def save_prefs(d: dict):
    os.makedirs(HIST_DIR, exist_ok=True)
    tmp = PREFS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, PREFS_PATH)
