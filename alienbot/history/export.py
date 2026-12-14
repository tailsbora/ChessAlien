"""Export saved games: PGN (any chess program), JSON (everything incl. analysis) or CSV (one summary row per game)."""
from __future__ import annotations

import csv
import io
import json
import time
from dataclasses import asdict

import chess
import chess.pgn

from .analysis import LABEL


def to_pgn(g) -> str:
    game = chess.pgn.Game()
    game.headers["Event"] = "Chess Alien game"
    game.headers["Site"] = "Screen capture"
    game.headers["Date"] = time.strftime("%Y.%m.%d", time.localtime(g.started))
    you_white = g.my_color is not False
    opp = g.opponent or "Opponent"
    game.headers["White"] = "You" if you_white else opp
    game.headers["Black"] = opp if you_white else "You"
    game.headers["Result"] = g.result
    if g.start_fen != chess.STARTING_FEN:
        game.headers["SetUp"], game.headers["FEN"] = "1", g.start_fen
    a = g.analysis
    if a:
        game.headers["WhiteAccuracy"] = str(a["white"]["accuracy"])
        game.headers["BlackAccuracy"] = str(a["black"]["accuracy"])
        if a.get("opening"):
            game.headers["Opening"] = a["opening"]
    node = game
    for i, u in enumerate(g.moves):
        node = node.add_variation(chess.Move.from_uci(u))
        if a and i < len(a["moves"]):
            node.comment = f"{LABEL[a['moves'][i]['cls']]}; eval {a['evals'][i + 1] / 100:+.2f}"
    out = io.StringIO()
    print(game, file=out, end="\n\n")
    return out.getvalue()


def export_games(games: list, path: str) -> int:
    """Write `games` to `path`; the format follows the extension (.pgn / .json / .csv). Returns the number of games."""
    ext = path.lower().rsplit(".", 1)[-1]
    if ext == "json":
        with open(path, "w", encoding="utf-8") as f:
            json.dump([asdict(g) for g in games], f, indent=2)
    elif ext == "csv":
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "you_played", "opponent", "result", "moves", "your_accuracy", "opponent_accuracy", "opening",
                        "your_blunders", "your_mistakes", "your_misses", "your_inaccuracies"])
            for g in games:
                a, yw = g.analysis, g.my_color is not False
                y = a["white" if yw else "black"] if a else None
                o = a["black" if yw else "white"] if a else None
                c = y["counts"] if y else {}
                w.writerow([time.strftime("%Y-%m-%d %H:%M", time.localtime(g.started)), "white" if yw else "black", g.opponent, g.result,
                            (len(g.moves) + 1) // 2, y and y["accuracy"], o and o["accuracy"], a and a.get("opening") or "",
                            c.get("blunder", ""), c.get("mistake", ""), c.get("miss", ""), c.get("inaccuracy", "")])
    else:
        with open(path, "w", encoding="utf-8") as f:
            for g in games:
                f.write(to_pgn(g))
    return len(games)
