"""Opening book. Each entry: (name, side the USER plays, moves in SAN incl. the opponent's expected replies).

The suggestion follows the line while the position on the board matches a position of the line (transpositions work);
as soon as the opponent leaves the book, the engine takes over. "Auto" = no book, the engine decides everything.
"""
from __future__ import annotations

from dataclasses import dataclass

import chess

W, B = "white", "black"

_RAW: list[tuple[str, str, str]] = [
    # ------------------------------------------------------------------ playing WHITE
    ("Italian Game: Giuoco Piano", W, "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O"),
    ("Italian Game: Giuoco Pianissimo", W, "e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6 O-O d6 c3 a6 Re1"),
    ("Italian Game: Evans Gambit", W, "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O"),
    ("Italian Game: Two Knights, Knight Attack", W, "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6 dxc6 bxc6 Be2"),
    ("Italian Game: Fried Liver Attack", W, "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6 Nc3"),
    ("Italian Game: Max Lange Attack", W, "e4 e5 Nf3 Nc6 Bc4 Nf6 d4 exd4 O-O Bc5 e5 d5 exf6 dxc4 Re1+"),
    ("Italian Game: Hungarian Defence", W, "e4 e5 Nf3 Nc6 Bc4 Be7 d4 exd4 Nxd4 Nf6 Nc3 O-O"),
    ("Ruy Lopez: Morphy Defence", W, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O"),
    ("Ruy Lopez: Closed, Chigorin", W, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Na5 Bc2 c5 d4 Qc7"),
    ("Ruy Lopez: Berlin Defence", W, "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8"),
    ("Ruy Lopez: Exchange Variation", W, "e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6 O-O f6 d4 exd4 Nxd4 c5 Nb3 Qxd1 Rxd1"),
    ("Ruy Lopez: Open Variation", W, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Nxe4 d4 b5 Bb3 d5 dxe5 Be6 c3 Be7"),
    ("Ruy Lopez: Marshall Attack", W, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5 exd5 Nxd5 Nxe5 Nxe5 Rxe5 c6"),
    ("Ruy Lopez: Anti-Marshall", W, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O a4 b4 d3 d6 a5"),
    ("Scotch Game", W, "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5 c4 Ba6"),
    ("Scotch Game: Classical", W, "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6 c3 Nge7 Bc4 O-O O-O Bb6"),
    ("Scotch Gambit", W, "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Nf6 e5 d5 Bb5 Ne4 Nxd4 Bd7"),
    ("Vienna Game", W, "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3 Be7 d4 O-O Bd3 f5 exf6 Bxf6"),
    ("Vienna Gambit", W, "e4 e5 Nc3 Nf6 f4 exf4 e5 Qe7 Qe2 Ng8 Nf3 Nc6 d4"),
    ("King's Gambit Accepted", W, "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ng5 h6 Nxf7 Kxf7 d4"),
    ("King's Gambit: Bishop's Gambit", W, "e4 e5 f4 exf4 Bc4 Nf6 Nc3 c6 Nf3 d5 exd5 cxd5 Bb3 Bd6 d4"),
    ("King's Gambit Declined", W, "e4 e5 f4 Bc5 Nf3 d6 c3 Nf6 d4 exd4 cxd4 Bb6"),
    ("King's Gambit: Falkbeer Counter", W, "e4 e5 f4 d5 exd5 e4 d3 Nf6 dxe4 Nxe4 Nf3 Bc5 Qe2 Bf5 Nc3 Qe7"),
    ("Bishop's Opening", W, "e4 e5 Bc4 Nf6 d3 c6 Nf3 d5 Bb3 Bd6 Nc3 O-O"),
    ("Danish Gambit", W, "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 d5 Bxd5 Nf6 Bxf7+ Kxf7 Qxd8 Bb4+"),
    ("Center Game", W, "e4 e5 d4 exd4 Qxd4 Nc6 Qe3 Nf6 Nc3 Bb4 Bd2 O-O O-O-O Re8"),
    ("Ponziani Opening", W, "e4 e5 Nf3 Nc6 c3 d5 Qa4 f6 exd5 Qxd5 d3 Bg4 Nbd2 O-O-O"),
    ("Four Knights Game: Spanish", W, "e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5 Bb4 O-O O-O d3 d6 Bg5 Bxc3 bxc3 Qe7"),
    ("Four Knights Game: Scotch", W, "e4 e5 Nf3 Nc6 Nc3 Nf6 d4 exd4 Nxd4 Bb4 Nxc6 bxc6 Bd3 d5 exd5 cxd5 O-O O-O"),
    ("Three Knights Game", W, "e4 e5 Nf3 Nc6 Nc3 Bb4 Nd5 Nf6 Nxb4 Nxb4 d4 d6 Bc4 Nxc4 Qa4+ c6"),
    ("Petroff: Classical Attack", W, "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3 Nc6 O-O Be7 c4 Nb4 Be2 O-O"),
    ("Philidor Defence: Exchange (as White)", W, "e4 e5 Nf3 d6 d4 exd4 Nxd4 Nf6 Nc3 Be7 Bf4 O-O Qd2 Nc6"),
    ("Sicilian: Open, Najdorf English Attack", W, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Be7 Qd2 O-O O-O-O"),
    ("Sicilian: Open, Classical Richter-Rauzer", W, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 Nc6 Bg5 e6 Qd2 a6 O-O-O Bd7 f4 b5"),
    ("Sicilian: Alapin", W, "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3 Nc6 cxd4 d6 Bc4 Nb6 Bb5 dxe5 Nxe5 Bd7"),
    ("Sicilian: Smith-Morra Gambit", W, "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 e6 O-O Nf6 Qe2 Be7 Rd1 e5"),
    ("Sicilian: Grand Prix Attack", W, "e4 c5 Nc3 Nc6 f4 g6 Nf3 Bg7 Bc4 e6 f5 Nge7 d3 d5"),
    ("Sicilian: Closed", W, "e4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 d3 d6 Be3 e5 Qd2 Nge7 Nge2 O-O"),
    ("Sicilian: Bowling Alley (Bb5)", W, "e4 c5 Nf3 Nc6 Bb5 g6 Bxc6 dxc6 d3 Bg7 h3 Nf6 Nc3 O-O Bg5 Qc7"),
    ("Sicilian: Kan, Maroczy Bind", W, "e4 c5 Nf3 e6 d4 cxd4 Nxd4 a6 c4 Nf6 Nc3 Bb4 Qd3 Nc6 Nxc6 bxc6 Bd2 d5"),
    ("Sicilian: Sveshnikov, Chelyabinsk", W, "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5 Ndb5 d6 Bg5 a6 Na3 b5 Nd5 Be7 Bxf6 Bxf6 c3 O-O"),
    ("French: Advance", W, "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 a3 Nh6 b4 cxd4 cxd4 Nf5"),
    ("French: Exchange", W, "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3 Bd6 O-O O-O Bg5 Bg4 Nbd2 Nbd7"),
    ("French: Tarrasch", W, "e4 e6 d4 d5 Nd2 Nf6 e5 Nfd7 Bd3 c5 c3 Nc6 Ne2 cxd4 cxd4 f6 exf6 Nxf6 Nf3 Bd6"),
    ("French: Classical", W, "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 Bxe7 Qxe7 f4 O-O Nf3 c5"),
    ("French: Winawer, Poisoned Pawn", W, "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 Qc7 Qxg7 Rg8 Qxh7 cxd4 Ne2 Nbc6 f4 Bd7"),
    ("Caro-Kann: Advance", W, "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5 Be3 Nd7 O-O Ne7 c3 Nc6"),
    ("Caro-Kann: Classical", W, "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7 h5 Bh7 Bd3 Bxd3 Qxd3 e6"),
    ("Caro-Kann: Exchange", W, "e4 c6 d4 d5 exd5 cxd5 Bd3 Nc6 c3 Nf6 Bf4 Bg4 Qb3 Qd7 Nd2 e6"),
    ("Caro-Kann: Panov-Botvinnik Attack", W, "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3 Be7 cxd5 Nxd5 Bd3 Nc6 O-O O-O"),
    ("Scandinavian: Main Line", W, "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4 Bf5 Bd2 e6 Nd5 Qd8"),
    ("Scandinavian: Modern", W, "e4 d5 exd5 Nf6 d4 Nxd5 Nf3 g6 Be2 Bg7 O-O O-O c4 Nb6 Nc3 Nc6"),
    ("Alekhine Defence: Four Pawns Attack", W, "e4 Nf6 e5 Nd5 d4 d6 c4 Nb6 f4 dxe5 fxe5 Nc6 Be3 Bf5 Nc3 e6"),
    ("Alekhine Defence: Modern", W, "e4 Nf6 e5 Nd5 d4 d6 Nf3 Bg4 Be2 e6 O-O Be7 c4 Nb6 Nc3 O-O"),
    ("Pirc Defence: Austrian Attack", W, "e4 d6 d4 Nf6 Nc3 g6 f4 Bg7 Nf3 O-O Bd3 Na6 O-O c5 d5 Qb6"),
    ("Pirc Defence: Classical", W, "e4 d6 d4 Nf6 Nc3 g6 Nf3 Bg7 Be2 O-O O-O c6 a4 Nbd7 h3 Qc7"),
    ("Modern Defence: Averbakh", W, "e4 g6 d4 Bg7 Nc3 d6 Be3 a6 Qd2 b5 f3 Nd7 Nge2 Ngf6 Bh6 O-O"),
    ("Queen's Gambit Declined: Orthodox", W, "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5"),
    ("Queen's Gambit Declined: Exchange", W, "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3 O-O Bd3 Nbd7 Nge2 Re8 O-O c6"),
    ("Queen's Gambit Declined: Tartakower", W, "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6 cxd5 Nxd5 Bxe7 Qxe7"),
    ("Queen's Gambit Accepted", W, "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Nc6 Rd1 Qc7"),
    ("Slav Defence: Main Line", W, "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O O-O Qe2 Nbd7"),
    ("Slav Defence: Exchange", W, "d4 d5 c4 c6 cxd5 cxd5 Nc3 Nf6 Bf4 Nc6 e3 a6 Nf3 Bf5 Qb3 Qd7"),
    ("Semi-Slav: Meran", W, "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5 Bd3 Bb7 O-O a6 e4 c5"),
    ("Semi-Slav: Botvinnik", W, "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 Bg5 dxc4 e4 b5 e5 h6 Bh4 g5 Nxg5 hxg5 Bxg5 Nbd7"),
    ("Catalan Opening", W, "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O O-O dxc4 Qc2 a6 Qxc4 b5 Qc2 Bb7"),
    ("Catalan: Closed", W, "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O O-O Nbd7 Qc2 c6 Nbd2 b6 e4 Bb7"),
    ("London System", W, "d4 d5 Bf4 Nf6 e3 e6 Nf3 c5 c3 Nc6 Nbd2 Bd6 Bg3 O-O Bd3 b6"),
    ("London System: vs King's Indian setup", W, "d4 Nf6 Bf4 g6 e3 Bg7 Nf3 O-O h3 d6 Be2 Nbd7 O-O b6 c3 Bb7"),
    ("Jobava London", W, "d4 d5 Nc3 Nf6 Bf4 c6 Nb5 e5 Bxe5 Nbd7 Bg3 Qa5+ Qd2 Qxb5 e4 Nxe4"),
    ("Colle System", W, "d4 d5 Nf3 Nf6 e3 e6 Bd3 c5 c3 Nc6 Nbd2 Bd6 O-O O-O dxc5 Bxc5 e4 dxe4 Nxe4 Be7"),
    ("Colle-Zukertort", W, "d4 d5 Nf3 Nf6 e3 e6 Bd3 c5 b3 Nc6 O-O Bd6 Bb2 O-O c4 b6 Nc3 Bb7"),
    ("Torre Attack", W, "d4 Nf6 Nf3 e6 Bg5 c5 e3 Be7 Nbd2 b6 Bd3 Bb7 c3 d5 Qe2 Nbd7 O-O O-O"),
    ("Trompowsky Attack", W, "d4 Nf6 Bg5 Ne4 Bf4 c5 f3 Qa5+ c3 Nf6 d5 Qb6 Qd2 Qxb2 Nd2 e6 e4 exd5 e5 Nh5"),
    ("Veresov Attack", W, "d4 d5 Nc3 Nf6 Bg5 Nbd7 Nf3 e6 e4 dxe4 Nxe4 Be7 Nxf6+ Nxf6 Bxf6 Bxf6 Qd2 O-O"),
    ("Stonewall Attack", W, "d4 d5 e3 Nf6 Bd3 c5 c3 Nc6 f4 Bg4 Nf3 e6 Nbd2 Bd6 O-O O-O"),
    ("Blackmar-Diemer Gambit", W, "d4 d5 e4 dxe4 Nc3 Nf6 f3 exf3 Nxf3 e6 Bd3 Bb4 O-O O-O Qe1 Bxc3 Qxc3"),
    ("Englund Gambit Refutation", W, "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+ Bd2 Qxb2 Bc3 Bb4 Qd2 Bxc3 Nxc3 Qb4"),
    ("Dutch Defence: vs Leningrad", W, "d4 f5 g3 Nf6 Bg2 g6 Nf3 Bg7 O-O O-O c4 d6 Nc3 Qe8 d5 Na6"),
    ("Dutch Defence: vs Stonewall", W, "d4 f5 g3 Nf6 Bg2 e6 Nf3 d5 O-O Bd6 c4 c6 b3 Qe7 Ba3 Bxa3 Nxa3 O-O"),
    ("King's Indian: Classical Main Line", W, "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 Ne1 Nd7 Nd3 f5"),
    ("King's Indian: Sämisch", W, "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3 e5 Nge2 c6 Qd2 Nbd7 O-O-O a6"),
    ("King's Indian: Four Pawns Attack", W, "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f4 O-O Nf3 c5 d5 e6 Be2 exd5 cxd5 Bg4"),
    ("Grünfeld: Exchange", W, "d4 Nf6 c4 g6 Nc3 d5 cxd5 Nxd5 e4 Nxc3 bxc3 Bg7 Nf3 c5 Rb1 O-O Be2 cxd4 cxd4 Qa5+"),
    ("Grünfeld: Russian System", W, "d4 Nf6 c4 g6 Nc3 d5 Nf3 Bg7 Qb3 dxc4 Qxc4 O-O e4 Bg4 Be3 Nfd7 Qb3 Nb6"),
    ("Nimzo-Indian: Classical (Qc2)", W, "d4 Nf6 c4 e6 Nc3 Bb4 Qc2 O-O a3 Bxc3+ Qxc3 b6 Bg5 Bb7 e3 d6 f3 Nbd7"),
    ("Nimzo-Indian: Rubinstein (e3)", W, "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5 O-O Nc6 a3 Bxc3 bxc3 dxc4 Bxc4 Qc7"),
    ("Queen's Indian: Petrosian", W, "d4 Nf6 c4 e6 Nf3 b6 a3 Bb7 Nc3 d5 cxd5 Nxd5 Qc2 Nxc3 Qxc3 Be7 e4 O-O"),
    ("Bogo-Indian Defence", W, "d4 Nf6 c4 e6 Nf3 Bb4+ Bd2 Qe7 g3 Nc6 Nc3 Bxc3 Bxc3 Ne4 Rc1 O-O Bg2 d6"),
    ("Benoni: Modern, Classical", W, "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6 e4 g6 Nf3 Bg7 Be2 O-O O-O Re8 Nd2 Na6"),
    ("Benko Gambit Accepted", W, "d4 Nf6 c4 c5 d5 b5 cxb5 a6 bxa6 Bxa6 Nc3 d6 e4 Bxf1 Kxf1 g6 g3 Bg7 Kg2 O-O"),
    ("Budapest Gambit Refutation", W, "d4 Nf6 c4 e5 dxe5 Ng4 Bf4 Nc6 Nf3 Bb4+ Nbd2 Qe7 e3 Ngxe5 Nxe5 Nxe5 Be2 O-O"),
    ("English: Symmetrical", W, "c4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 Nf3 e6 O-O Nge7 d3 O-O a3 d5"),
    ("English: Reversed Sicilian", W, "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2 Nb6 O-O Be7 d3 O-O"),
    ("English: Four Knights", W, "c4 e5 Nc3 Nf6 Nf3 Nc6 e3 Bb4 Qc2 Bxc3 Qxc3 Qe7 a3 d6 b4 a5 b5 Nb8"),
    ("English: Agincourt / King's English", W, "c4 e5 g3 Nf6 Bg2 d5 cxd5 Nxd5 Nc3 Nb6 Nf3 Nc6 O-O Be7 d3 O-O"),
    ("Réti Opening", W, "Nf3 d5 c4 e6 g3 Nf6 Bg2 Be7 O-O O-O b3 c5 Bb2 Nc6 e3 b6"),
    ("Réti: King's Indian Attack", W, "Nf3 d5 g3 Nf6 Bg2 c6 O-O Bg4 d3 Nbd7 Nbd2 e5 e4 Bd6 Qe1 O-O"),
    ("King's Indian Attack vs French", W, "e4 e6 d3 d5 Nd2 Nf6 Ngf3 c5 g3 Nc6 Bg2 Be7 O-O O-O Re1 b5 e5 Nd7"),
    ("Bird's Opening", W, "f4 d5 Nf3 Nf6 e3 g6 b3 Bg7 Bb2 O-O Be2 c5 O-O Nc6 Ne5 Qc7"),
    ("Larsen's Opening", W, "b3 e5 Bb2 Nc6 e3 d5 Bb5 Bd6 f4 Qh4+ g3 Qe7 Nf3 Nf6 Bxc6+ bxc6"),
    ("Polish (Sokolsky) Opening", W, "b4 e5 Bb2 Bxb4 Bxe5 Nf6 Nf3 O-O e3 d6 Bb2 Nc6 c4 Bg4"),
    ("Grob Opening", W, "g4 d5 Bg2 Bxg4 c4 c6 cxd5 cxd5 Qb3 Bxd1 Bxd5 e6 Bxb7 Nd7 Bxa8 Qxa8"),
    ("Nimzowitsch-Larsen Attack", W, "b3 d5 Bb2 Nf6 e3 e6 Nf3 Be7 Be2 O-O O-O c5 d3 Nc6 Nbd2 b6"),
    ("Zukertort / Catalan-style", W, "Nf3 Nf6 g3 g6 Bg2 Bg7 O-O O-O d3 d6 c4 Nc6 Nc3 a6 Rb1 Rb8 a3 b5"),
    # ------------------------------------------------------------------ playing BLACK
    ("Sicilian: Najdorf", B, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Nbd7 Qd2 b5 O-O-O Rc8"),
    ("Sicilian: Najdorf, 6.Bg5", B, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Be7 Qf3 Qc7 O-O-O Nbd7 g4 b5"),
    ("Sicilian: Dragon", B, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be3 Bg7 f3 O-O Qd2 Nc6 Bc4 Bd7 O-O-O Rc8"),
    ("Sicilian: Accelerated Dragon", B, "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 c4 Bg7 Be3 Nf6 Nc3 Ng4 Qxg4 Nxd4 Qd1 Ne6"),
    ("Sicilian: Scheveningen", B, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 e6 Be2 Be7 O-O O-O f4 Nc6 Be3 a6 Kh1 Qc7"),
    ("Sicilian: Sveshnikov", B, "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5 Ndb5 d6 Bg5 a6 Na3 b5 Bxf6 gxf6 Nd5 f5"),
    ("Sicilian: Classical", B, "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 Nc6 Bg5 e6 Qd2 a6 O-O-O Bd7 f4 Be7 Nf3 b5"),
    ("Sicilian: Taimanov", B, "e4 c5 Nf3 e6 d4 cxd4 Nxd4 Nc6 Nc3 Qc7 Be3 a6 Be2 Nf6 O-O Bb4 Na4 Be7"),
    ("Sicilian: Kan", B, "e4 c5 Nf3 e6 d4 cxd4 Nxd4 a6 Bd3 Bc5 Nb3 Be7 Qe2 d6 O-O Nd7 c4 Ngf6"),
    ("Sicilian: Four Knights", B, "e4 c5 Nf3 e6 d4 cxd4 Nxd4 Nf6 Nc3 Nc6 Ndb5 d6 Bf4 e5 Bg5 a6 Na3 b5 Nd5 Qa5+"),
    ("Sicilian: Alapin Defence", B, "e4 c5 c3 d5 exd5 Qxd5 d4 Nf6 Nf3 e6 Be2 Nc6 O-O cxd4 cxd4 Bd6"),
    ("Sicilian: Smith-Morra (declined)", B, "e4 c5 d4 cxd4 c3 Nf6 e5 Nd5 cxd4 d6 Nf3 Nc6 Bc4 Nb6 Bb5 dxe5 Nxe5 Bd7"),
    ("Sicilian: Closed", B, "e4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 d3 d6 f4 e6 Nf3 Nge7 O-O O-O Be3 Nd4"),
    ("Sicilian: Rossolimo", B, "e4 c5 Nf3 Nc6 Bb5 g6 Bxc6 dxc6 d3 Bg7 h3 Nf6 Nc3 Nd7 Be3 e5 Qd2 Qe7"),
    ("Sicilian: Grand Prix", B, "e4 c5 Nc3 Nc6 f4 g6 Nf3 Bg7 Bc4 e6 f5 Nge7 fxe6 fxe6 d3 d5 Bb3 O-O"),
    ("French Defence: Winawer", B, "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 Qc7 Qxg7 Rg8 Qxh7 cxd4 Ne2 Nbc6"),
    ("French Defence: Classical", B, "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 Bxe7 Qxe7 f4 O-O Nf3 c5 dxc5 Nc6 Qd2 f6"),
    ("French Defence: Tarrasch", B, "e4 e6 d4 d5 Nd2 Nf6 e5 Nfd7 Bd3 c5 c3 Nc6 Ne2 cxd4 cxd4 f6 exf6 Nxf6 Nf3 Bd6"),
    ("French Defence: Advance", B, "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 a3 c4 Nbd2 Na5 Be2 Bd7 O-O Ne7"),
    ("French Defence: Exchange", B, "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3 Bd6 O-O O-O Bg5 Bg4 Nbd2 Nbd7 c3 c6"),
    ("French Defence: Rubinstein", B, "e4 e6 d4 d5 Nc3 dxe4 Nxe4 Nd7 Nf3 Ngf6 Nxf6+ Nxf6 Bd3 c5 Qe2 Be7 dxc5 Qa5+"),
    ("Caro-Kann: Classical", B, "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7 h5 Bh7 Bd3 Bxd3 Qxd3 e6 Bf4 Ngf6 O-O-O Be7"),
    ("Caro-Kann: Advance", B, "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5 Be3 cxd4 Nxd4 Nd7 Nd2 Ne7 Nf1 Nb6"),
    ("Caro-Kann: Exchange", B, "e4 c6 d4 d5 exd5 cxd5 Bd3 Nc6 c3 Nf6 Bf4 Bg4 Qb3 Qd7 Nd2 e6 Ngf3 Bd6"),
    ("Caro-Kann: Panov Attack", B, "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3 Be7 cxd5 Nxd5 Bd3 Nc6 O-O O-O Re1 Nf6"),
    ("Caro-Kann: Two Knights", B, "e4 c6 Nc3 d5 Nf3 Bg4 h3 Bxf3 Qxf3 e6 d3 Nf6 g3 Nbd7 Bg2 Bb4 O-O O-O"),
    ("Scandinavian: Main Line", B, "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4 Bf5 Bd2 e6 Nd5 Qd8 Nxf6+ gxf6 Qe2 Bg7"),
    ("Scandinavian: Modern", B, "e4 d5 exd5 Nf6 d4 Nxd5 Nf3 g6 Be2 Bg7 O-O O-O c4 Nb6 Nc3 Nc6 Be3 Bg4"),
    ("Alekhine Defence", B, "e4 Nf6 e5 Nd5 d4 d6 Nf3 Bg4 Be2 e6 O-O Be7 h3 Bh5 c4 Nb6 Nc3 O-O"),
    ("Pirc Defence", B, "e4 d6 d4 Nf6 Nc3 g6 Nf3 Bg7 Be2 O-O O-O c6 a4 Nbd7 h3 Qc7 Re1 e5"),
    ("Modern Defence", B, "e4 g6 d4 Bg7 Nc3 d6 Be3 a6 Qd2 b5 f3 Nd7 Nge2 Ngf6 Bh6 O-O Bxg7 Kxg7"),
    ("Petroff Defence", B, "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3 Nc6 O-O Be7 c4 Nb4 Be2 O-O Nc3 Bf5"),
    ("Philidor Defence", B, "e4 e5 Nf3 d6 d4 Nf6 Nc3 Nbd7 Bc4 Be7 O-O O-O Qe2 c6 a4 exd4 Nxd4 Re8"),
    ("Ruy Lopez: Berlin Wall", B, "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8 Nc3 Ke8 h3 h5"),
    ("Ruy Lopez: Marshall Attack", B, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5 exd5 Nxd5 Nxe5 Nxe5 Rxe5 c6 d4 Bd6"),
    ("Ruy Lopez: Closed (Zaitsev)", B, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Bb7 d4 Re8 Nbd2 Bf8"),
    ("Ruy Lopez: Open", B, "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Nxe4 d4 b5 Bb3 d5 dxe5 Be6 Nbd2 Nc5 c3 d4"),
    ("Ruy Lopez: Schliemann", B, "e4 e5 Nf3 Nc6 Bb5 f5 Nc3 fxe4 Nxe4 d5 Nxe5 dxe4 Nxc6 Qg5 Qe2 Nf6 Nxa7+ Bd7"),
    ("Italian: Giuoco Piano", B, "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O Re1 a6 Bb3 Ba7 h3 h6"),
    ("Italian: Two Knights Defence", B, "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6 dxc6 bxc6 Be2 h6 Nf3 e4 Ne5 Bd6"),
    ("Italian: Fried Liver (Traxler)", B, "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 Bc5 Nxf7 Bxf2+ Kxf2 Nxe4+ Kg1 Qh4 g3 Nxg3 Nxh8 Nxh1"),
    ("Scotch: Classical Defence", B, "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6 c3 Nge7 Bc4 Ne5 Bb3 Qg6 Nd2 d6"),
    ("Scotch: Mieses Variation", B, "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5 c4 Ba6 b3 g5"),
    ("Vienna: Falkbeer Defence", B, "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3 Be7 d4 O-O Bd3 f5 exf6 Bxf6 O-O Nc6"),
    ("Vienna: Mieses Variation", B, "e4 e5 Nc3 Nc6 Bc4 Nf6 d3 Na5 Nge2 Nxc4 dxc4 d6 f4 Be7 O-O O-O"),
    ("King's Gambit Accepted: Classical", B, "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ng5 h6 Nxf7 Kxf7 Bc4+ d5 Bxd5+ Kg7 d4 Nf6"),
    ("King's Gambit: Falkbeer Counter-Gambit", B, "e4 e5 f4 d5 exd5 e4 d3 Nf6 dxe4 Nxe4 Nf3 Bc5 Qe2 Bf5 Nc3 Qe7 Nxe4 Bxe4"),
    ("King's Gambit Declined: Classical", B, "e4 e5 f4 Bc5 Nf3 d6 c3 Nf6 d4 exd4 cxd4 Bb4+ Bd2 Bxd2+ Nbxd2 O-O"),
    ("Danish Gambit Declined", B, "e4 e5 d4 exd4 c3 d5 exd5 Qxd5 cxd4 Nc6 Nf3 Bg4 Be2 Nf6 Nc3 Bb4"),
    ("Center Game Declined", B, "e4 e5 d4 exd4 Qxd4 Nc6 Qe3 Nf6 Nc3 Bb4 Bd2 O-O O-O-O Re8 Qg3 Bxc3"),
    ("Latvian Gambit", B, "e4 e5 Nf3 f5 Nxe5 Qf6 d4 d6 Nc4 fxe4 Nc3 Qg6 Ne3 c6 Be2 Be6"),
    ("Elephant Gambit", B, "e4 e5 Nf3 d5 exd5 e4 Qe2 Nf6 d3 Bc5 dxe4 O-O Bg5 Re8 Nbd2 Nbd7"),
    ("Queen's Gambit Declined: Orthodox", B, "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5 Bxe7 Qxe7"),
    ("Queen's Gambit Declined: Tartakower", B, "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6 cxd5 Nxd5 Bxe7 Qxe7 Nxd5 exd5"),
    ("Queen's Gambit Declined: Lasker", B, "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 Ne4 Bxe7 Qxe7 cxd5 Nxc3 bxc3 exd5"),
    ("Queen's Gambit Accepted", B, "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Nc6 Rd1 Qc7 Nc3 Bb7"),
    ("Slav Defence", B, "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O Nbd7 Qe2 Bg6 e4 O-O"),
    ("Semi-Slav: Meran", B, "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5 Bd3 Bb7 O-O a6 e4 c5 d5 Qc7"),
    ("Semi-Slav: Anti-Moscow", B, "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 Bg5 h6 Bh4 dxc4 e4 g5 Bg3 b5 Be2 Bb7 O-O Nbd7"),
    ("Albin Counter-Gambit", B, "d4 d5 c4 e5 dxe5 d4 Nf3 Nc6 g3 Be6 Nbd2 Qd7 Bg2 O-O-O O-O Bh3"),
    ("Chigorin Defence", B, "d4 d5 c4 Nc6 Nc3 dxc4 Nf3 Bg4 e3 e6 Bxc4 Nf6 O-O Bd6 h3 Bh5"),
    ("Nimzo-Indian: Classical", B, "d4 Nf6 c4 e6 Nc3 Bb4 Qc2 O-O a3 Bxc3+ Qxc3 b6 Bg5 Bb7 e3 d6 f3 Nbd7 Ne2 Qe8"),
    ("Nimzo-Indian: Rubinstein", B, "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5 O-O Nc6 a3 Bxc3 bxc3 dxc4 Bxc4 Qc7 Bd3 e5"),
    ("Queen's Indian Defence", B, "d4 Nf6 c4 e6 Nf3 b6 g3 Bb7 Bg2 Be7 O-O O-O Nc3 Ne4 Qc2 Nxc3 Qxc3 c5 Rd1 Bf6"),
    ("Bogo-Indian Defence", B, "d4 Nf6 c4 e6 Nf3 Bb4+ Bd2 Qe7 g3 Nc6 Nc3 Bxc3 Bxc3 Ne4 Rc1 O-O Bg2 d6 O-O Nxc3"),
    ("Catalan: Open", B, "d4 Nf6 c4 e6 g3 d5 Bg2 dxc4 Nf3 Be7 O-O O-O Qc2 a6 Qxc4 b5 Qc2 Bb7 Bd2 Nc6"),
    ("King's Indian: Classical", B, "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 Ne1 Nd7 Nd3 f5 Bd2 Nf6"),
    ("King's Indian: Sämisch", B, "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3 e5 Nge2 c6 Qd2 Nbd7 O-O-O a6 Kb1 b5"),
    ("King's Indian: Fianchetto", B, "d4 Nf6 c4 g6 g3 Bg7 Bg2 O-O Nc3 d6 Nf3 Nbd7 O-O e5 e4 c6 h3 Qb6"),
    ("Grünfeld Defence: Exchange", B, "d4 Nf6 c4 g6 Nc3 d5 cxd5 Nxd5 e4 Nxc3 bxc3 Bg7 Nf3 c5 Rb1 O-O Be2 cxd4 cxd4 Qa5+ Bd2 Qxa2"),
    ("Grünfeld Defence: Russian", B, "d4 Nf6 c4 g6 Nc3 d5 Nf3 Bg7 Qb3 dxc4 Qxc4 O-O e4 Bg4 Be3 Nfd7 Qb3 Nb6 Rd1 Nc6"),
    ("Modern Benoni", B, "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6 e4 g6 Nf3 Bg7 Be2 O-O O-O Re8 Nd2 Na6 f3 Nc7"),
    ("Benko Gambit", B, "d4 Nf6 c4 c5 d5 b5 cxb5 a6 bxa6 Bxa6 Nc3 d6 e4 Bxf1 Kxf1 g6 g3 Bg7 Kg2 O-O Nf3 Nbd7"),
    ("Budapest Gambit", B, "d4 Nf6 c4 e5 dxe5 Ng4 Bf4 Nc6 Nf3 Bb4+ Nbd2 Qe7 e3 Ngxe5 Nxe5 Nxe5 Be2 O-O O-O Bxd2"),
    ("Old Indian Defence", B, "d4 Nf6 c4 d6 Nc3 Nbd7 e4 e5 Nf3 Be7 Be2 O-O O-O c6 Qc2 Re8 Rd1 Bf8"),
    ("Dutch Defence: Leningrad", B, "d4 f5 g3 Nf6 Bg2 g6 Nf3 Bg7 O-O O-O c4 d6 Nc3 Qe8 d5 Na6 Rb1 Bd7"),
    ("Dutch Defence: Stonewall", B, "d4 f5 g3 Nf6 Bg2 e6 Nf3 d5 O-O Bd6 c4 c6 b3 Qe7 Ba3 Bxa3 Nxa3 O-O Qc2 Ne4"),
    ("Dutch Defence: Classical", B, "d4 f5 g3 Nf6 Bg2 e6 Nf3 Be7 O-O O-O c4 d6 Nc3 Qe8 Qc2 Qh5 b3 Nc6"),
    ("English: Symmetrical Defence", B, "c4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 Nf3 e6 O-O Nge7 d3 O-O a3 d5 Rb1 b6"),
    ("English: Reversed Dragon", B, "c4 e5 Nc3 Nc6 g3 g6 Bg2 Bg7 d3 d6 Rb1 a5 a3 Nge7 Bd2 O-O"),
    ("English: King's English, Four Knights", B, "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2 Nb6 O-O Be7 d3 O-O Be3 f5"),
    ("English: Anglo-Indian (e6)", B, "c4 Nf6 Nc3 e6 e4 d5 e5 d4 exf6 dxc3 bxc3 Qxf6 d4 Nc6 Nf3 Bd7"),
    ("English: Mikenas-Carls", B, "c4 Nf6 Nc3 e6 e4 d5 e5 d4 exf6 dxc3 bxc3 Qxf6 Nf3 Nc6 d4 Bd7 Bd3 O-O-O"),
    ("Réti Opening: Main Line", B, "Nf3 d5 c4 d4 b4 c5 e3 Nf6 exd4 cxd4 Bb2 e5 d3 Nc6 g3 Be7"),
    ("Réti: Slav Setup", B, "Nf3 d5 c4 c6 b3 Nf6 g3 Bf5 Bg2 e6 Bb2 Nbd7 O-O Be7 d3 h6"),
    ("London System: vs ...d5 and ...c5", B, "d4 d5 Bf4 c5 e3 Nc6 c3 Nf6 Nd2 e6 Ngf3 Bd6 Bg3 O-O Bd3 Qe7"),
    ("London System: vs Bishop Pair (Bd6)", B, "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nd2 e6 Ngf3 Bd6 Bg3 O-O Bd3 b6 Ne5 Bb7"),
    ("Colle System: Solid Reply", B, "d4 d5 Nf3 Nf6 e3 e6 Bd3 c5 c3 Nc6 Nbd2 Bd6 O-O O-O dxc5 Bxc5 e4 dxe4 Nxe4 Be7"),
    ("Trompowsky: ...Ne4 Main", B, "d4 Nf6 Bg5 Ne4 Bf4 c5 f3 Qa5+ c3 Nf6 d5 Qb6 Qd2 Qxb2 Nd2 e6 e4 exd5 e5 Nh5"),
    ("Veresov: Classical Reply", B, "d4 d5 Nc3 Nf6 Bg5 Nbd7 Nf3 e6 e4 dxe4 Nxe4 Be7 Nxf6+ Nxf6 Bxf6 Bxf6 Qd2 O-O Bd3 c5"),
    ("Englund Gambit", B, "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+ Bd2 Qxb2 Bc3 Bb4 Qd2 Bxc3 Nxc3 Qb4 e3 Nge7"),
    ("Owen's Defence", B, "e4 b6 d4 Bb7 Bd3 e6 Nf3 Nf6 Nbd2 c5 c3 Be7 O-O O-O Qe2 d6"),
    ("St. George Defence", B, "e4 a6 d4 b5 Nf3 Bb7 Bd3 Nf6 Qe2 e6 a4 b4 Nbd2 c5 c3 bxc3 bxc3 Nc6"),
    ("Nimzowitsch Defence", B, "e4 Nc6 Nf3 d6 d4 Nf6 Nc3 Bg4 Be3 e6 Be2 Be7 O-O O-O h3 Bh5 d5 exd5"),
    ("Ponziani: Reply (…d5)", B, "e4 e5 Nf3 Nc6 c3 d5 Qa4 f6 exd5 Qxd5 d3 Bg4 Nbd2 O-O-O Be2 Qd7"),
    ("Four Knights: Symmetrical", B, "e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5 Bb4 O-O O-O d3 d6 Bg5 Bxc3 bxc3 Qe7 Re1 Nd8 d4 Ng6"),
    ("Bird's Opening: Reply", B, "f4 d5 Nf3 Nf6 e3 g6 b3 Bg7 Bb2 O-O Be2 c5 O-O Nc6 Ne5 Qc7 Nxc6 bxc6"),
    ("Larsen's Opening: Reply", B, "b3 e5 Bb2 Nc6 e3 d5 Bb5 Bd6 f4 Qh4+ g3 Qe7 Nf3 Nf6 Bxc6+ bxc6 Ne5 O-O"),
    ("Grob: Reply", B, "g4 d5 Bg2 Bxg4 c4 c6 cxd5 cxd5 Qb3 Bxd1 Bxd5 e6 Bxb7 Nd7 Bxa8 Qxa8 Kxd1 Ngf6"),
]


@dataclass(frozen=True)
class Opening:
    name: str
    side: str  # "white" | "black": the colour the USER plays
    san: str
    moves: tuple[chess.Move, ...]
    keys: tuple  # position key before each move

    @property
    def user_color(self) -> bool:
        return self.side == W


def pos_key(board: chess.Board) -> tuple:
    return (board.board_fen(), board.turn, board.castling_xfen(), chess.square_name(board.ep_square) if board.ep_square else "")


def _parse(name: str, side: str, san: str) -> Opening | None:
    b = chess.Board()
    mv, keys = [], []
    for tok in san.split():
        try:
            m = b.parse_san(tok)
        except ValueError:
            break  # keep the legal prefix of a line rather than dropping the whole opening
        keys.append(pos_key(b))
        mv.append(m)
        b.push(m)
    if len(mv) < 4:
        return None
    return Opening(name, side, san, tuple(mv), tuple(keys))


OPENINGS: list[Opening] = [o for o in (_parse(*r) for r in _RAW) if o is not None]
BY_NAME: dict[tuple[str, str], Opening] = {(o.name, o.side): o for o in OPENINGS}


def openings_for(color: bool | None) -> list[Opening]:
    """Openings the user can play with this colour (None = unknown -> everything), sorted by name."""
    out = [o for o in OPENINGS if color is None or o.user_color == color]
    return sorted(out, key=lambda o: o.name.lower())


def encode(o: Opening) -> str:
    return f"{o.side}:{o.name}"


def decode(key: str) -> Opening | None:
    if not key or key == "auto" or ":" not in key:
        return None
    side, name = key.split(":", 1)
    return BY_NAME.get((name, side))


def book_move(board: chess.Board, key: str) -> tuple[chess.Move, str] | None:
    """Next book move of the chosen opening for the side to move, if the position is on the line."""
    o = decode(key)
    if o is None or o.user_color != board.turn:
        return None
    k = pos_key(board)
    for i, kk in enumerate(o.keys):
        if kk == k:
            mv = o.moves[i]
            return (mv, o.name) if mv in board.legal_moves else None
    return None
