<p align="center"><img src="assets/alienbot.png" width="120" alt="Chess Alien logo"></p>

<h1 align="center">Chess Alien</h1>

<p align="center">A desktop chess assistant. It reads the board on your screen, follows the game, and shows the best move
as an overlay when it is your turn.</p>

> **Fair play.** Chess Alien is for practice, analysis, bot games and training. Using a move assistant in rated games
> against real people on chess.com, lichess or anywhere else breaks their rules and can get your account closed.

## Features
- Finds the board automatically on any site or theme (manual region as fallback), reads every square and tracks the game move by move
- Stockfish-powered suggestions, shaped by your opponent's rating (400-3500); opening book selector
- Transparent click-through overlay: piece, path and target square with an accuracy percentage
- Optional **Auto-play** (off by default; Esc stops it)
- **History** tab: every game is saved and reviewed with an eval graph, move grades (Brilliant ... Blunder), accuracy and PGN / JSON / CSV export
- Five colour schemes, compact corner bar, optional random delay, smooth slider + typing inputs for every numeric setting
- Everything runs locally. Nothing is uploaded.

## Install
Requires Python 3.10+ and [Stockfish](https://stockfishchess.org/download/).

**Windows**
```powershell
git clone https://github.com/tailsbora/ChessAlien.git
cd ChessAlien
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Put the Stockfish `.exe` in an `engines` folder inside the project (or on your PATH, or set `STOCKFISH_PATH`), then run `run.bat`.

If Windows blocks `run.bat` or a venv `.exe` ("Application Control policy"), start it with `.venv\Scripts\python -m alienbot`,
or install without a venv: `python -m pip install --user -r requirements.txt` then `python -m alienbot`.

**macOS / Linux**
```sh
git clone https://github.com/tailsbora/ChessAlien.git
cd ChessAlien
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
brew install stockfish        # macOS      |   sudo apt install stockfish   # Debian / Ubuntu
./run.sh
```

## Platform status
| | Status |
|---|---|
| Windows 10/11 | Tested |
| macOS | Experimental - grant Screen Recording and Accessibility permission when asked |
| Linux | Experimental - X11 session needed for the overlay and Auto-play (Wayland blocks both) |

On macOS and Linux the overlay cannot be hidden from screen recordings.

## Optional: human-like neural net
`pip install torch` enables the experimental elo-conditioned policy network in `models/` (`alienbot/train` has the training code).
Stockfish alone needs nothing else.

## Development
```sh
python -m pytest tests
```
Layout: `alienbot/capture` (board detection, piece reading, move tracking), `alienbot/engine` (Stockfish, openings, net),
`alienbot/ui` (Qt interface), `alienbot/history` (game recorder and analysis).

## Licence
Copyright (C) 2026 tailsbora. Free software under the **GNU General Public License v3** - see [LICENSE](LICENSE).
Third-party components: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
