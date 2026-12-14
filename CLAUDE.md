# Alien Bot — project guide

Desktop chess assistant. By default it **never plays**: it reads the player's screen, works out the position,
and only *shows* a suggested move as an overlay when it is the user's turn. Optional **Auto-play** (off by default, switch on Play page + pill) physically clicks the move.

> Intended use: practice, analysis, bot games, training. Using any move assistant in live rated games on
> chess.com / lichess violates their fair-play rules. Keep this note in the About page.

## Decisions (agreed with user)
- Stack: **Python 3.14 + PySide6 (Qt) + PyTorch (CPU)**. venv at `.venv` (created with `--system-site-packages`;
  torch, numpy, opencv, mss, pillow, zstandard come from the global install). Run: `.venv\Scripts\python -m alienbot`.
- Model: **one elo-conditioned policy network**; elo 400..1800 in 100 steps (15 buckets). Medium data from Lichess
  monthly dumps (streamed, not fully downloaded). No GPU (AMD card) → CPU training, keep the net small.
- Board capture: **auto-detect + manual region fallback**. Pieces recognised by silhouette matching + move tracking.
- Percentage on target square = `p(move) / p(top move)` from the elo-conditioned policy (best move = 100%).
  The bot *samples* its move from the elo-adjusted distribution (temperature), so lower elos sometimes show <100%.

## Update (user feedback, Dec 2026)
- Default engine is now **Stockfish** (official sf_19 build in `engines/`, downloaded with user's OK). Moves are chosen
  only among lines with lichess-style accuracy >= 95 %; shortest mate always wins; displayed % = accuracy of the move.
- The Elo selector now means **opponent rating**. A pop-up asks for it whenever a new game (start position) is detected.
  Aggression scales with it (400 -> ruthless, 1800+ -> pure best move). `engine/stockfish.py`.
- The elo-conditioned net (`models/alienbot.pt`) stays as an optional "Human-like net" mode (Settings).
- Orientation (which colour the user plays) is locked while a game is tracked - majority-of-colours was unstable.

## UI spec
- Look: chess.com-style. Default scheme "Alien": near-black bg, dark green accents, rounded corners everywhere,
  frameless window with custom title bar. Colour schemes switchable in-app (Customization tab).
- Left icon sidebar with tabs (painted vector icons, no emoji): Play (bot), Capture, Customization (paintbrush),
  Settings (gear), About.
- Minimise → window animates to the **top-right** of the screen and becomes a tiny pill with ONLY: elo selector,
  colour-scheme cycle button, close button (+ small expand button). Restore animates back.
- Overlay (transparent, click-through, always on top, over the board): from-square + path squares orange (default),
  50 % alpha, destination square gets its own colour + percentage badge. All colours configurable.
- **Show nothing unless it is the user's turn** and the position is stable (debounced over several frames).

## Architecture (`alienbot/`)
- `config.py`   – JSON settings in `%APPDATA%/AlienBot/settings.json`
- `theme.py`    – colour schemes + QSS builder
- `ui/`         – main window, compact pill, pages, widgets, icons, overlay
- `capture/`    – `screen.py` (mss), `board_detect.py` (checker-pattern search), `pieces.py` (occupancy, colour, silhouette
                  classifier + learned templates), `tracker.py` (legal-move tracking, turn, orientation)
- `engine/`     – `encode.py` (board→planes, move↔index), `model.py` (ResNet policy w/ elo FiLM), `infer.py`
- `train/`      – `prepare.py` (stream Lichess .pgn.zst → npz), `train.py`
- `models/`     – trained weights (`alienbot.pt`); `data/` – prepared datasets (git-ignored)
- Overlay tint is *un-blended* from the capture before recognition (we know exact colours/alpha), so the overlay
  never corrupts what the bot sees; no capture-exclusion tricks.

## Conventions
- Board tensors always from the side-to-move perspective (mirror when black to move).
- Underpromotions unsupported (always queen).
- Keep UI code free of heavy work; capture/inference run in a worker `QThread`.
- Tests in `tests/` (pytest). Test board reader against the reference screenshots + synthetic renders.

## Loop until satisfactory
Build → run tests → launch app and screenshot → fix. Checklist for "done":
1. Model trains, top-1 accuracy rises with elo-appropriate numbers (~35-50 %), saved to `models/`.
2. Board reader gets the start position and the reference screenshot right.
3. Overlay shows only on user's turn, correct path squares, correct %.
4. UI themes switch live; minimise animation + compact pill work.
- Worker keeps tracker state when the board moves on screen; unchanged frames skip analysis; Settings has launch-at-startup. Stress matrix: tools/matrix.py.

## Update (Dec 2026, round 3)
- Font: **Lexend** (bundled `alienbot/assets/fonts/Lexend.ttf`, OFL, downloaded with user's OK), regular/medium weights only, no bold.
- Overlay: piece-to-move square is **light blue** (`from_color`), path orange, destination green; the percentage is big white text filling the destination tile (`ui/overlay.py:draw_percent`).
- Overlay stays until the piece is actually dropped: tracker `_in_hand` (lifted/dragged piece) + `OWN_FRAMES` (own move must persist 3 frames) + service `held` state. The first suggestion for a position is final (quick 120 ms answer is only replaced if the deeper search says it was < 95 %).
- Pill (minimised) now has a sub-section: mini board as detected + status + **opening selector** (`ui/opening_picker.py`, searchable, filtered to the user's colour). Same selector on the Play tab. Book in `engine/openings.py` (~200 lines of theory, position-matched so transpositions work); "auto" = engine only.
- Pieces: types come purely from the start position (a1/h1 rooks ...), any artwork. `PieceReader` keeps a library of up to 6 learned styles (`rescore` picks the fitting one on mid-game launch); side colour is split by brightness across the board (Otsu), not a fixed threshold.
- Lag fixes: process + Stockfish at BELOW_NORMAL priority, Stockfish 2 threads / 64 MB, numeric libs single-threaded, slower polling (250 ms) while waiting for the user's move.
- Round 4: own windows are excluded from screen capture (`ui/capture_guard.py`, WDA_EXCLUDEFROMCAPTURE) and the app is single-instance - the pill's mini board had been detected as the game board. The pill no longer shows a board. The opponent-rating pop-up opens top-right exactly under the pill bar (the "block"). Piece types: whole-board assignment (cluster consensus + piece counts via Hungarian) and `Tracker._known` keeps move-history types across resyncs; small misreads (<=2 squares) are ignored instead of triggering a resync. Engine: one full search per position (no weak locked quick answer), 3 threads.
- Round 6/7: Elo default 2500, no opponent prompt (`ask_opponent` off), always full-strength search; Hide button (pill + title bar, tray restores); fast drop detection (60 ms polling while a move is shown, OWN_FRAMES=2, `Tracker._dropped` centre check).
- Round 7 fix (verified on real chess.com bot frames, `tests/test_textured.py`): textured/inset squares were read as pieces. `PieceReader._empty_templates` builds the empty-square look per square colour (pixel median over the cleanest half of squares) and cell analysis subtracts it. Piece colour uses the fixed luminance rule whenever both sides are present (Otsu only as fallback). `Tracker._noise` resets on a found path.
- Round 8: overlay colours: from + path orange, destination blue (+ %), settings schema 3. Type assignment slot priors made nearly neutral (they turned a clear queen into a knight). Engine hiccups are retried, never cached; wrong side-to-move guess is retried with the other side; king-weighted orientation. `tools/e2e_frames.py` replays real chess.com frames through the whole worker (fake Grabber); jumps > 3 plies resync after ~2 s.
- Round 9 (verified live on chess.com bot games as white AND black, Grook textured theme + classic green theme; `ALIENBOT_TRACE=<file>` logs state changes, tracker decisions, slow loops and DBG lines):
  * Overlay badge square is a WILDCARD in the tracker (`Tracker._m` mask) - before, the destination square was assumed unchanged, so a dropped piece could never be committed and the overlay stayed until the opponent replied. Resync builds the badge square from history, not from the (text-covered) cell.
  * Drop check `_dropped` compares against where that kind of piece rests on this board (`_rest`), not a fixed centre; badge destination = dropped.
  * `_find_path`: pruned to moves touching differing squares (hopeless frames cost ~0 instead of 0.3 s), iterative deepening, loose pass tolerates a colour misread on squares the path itself touched; `_find_path_stray` handles an opponent move while our piece is dragged.
  * New game as the other colour: orientation re-checked (start position under the opposite orientation => flip). `learn_start`/`learn` refuse screens whose colours contradict the orientation, and self-learning only runs on boards tracked from a seen start position (`_trusted`) - a poisoned `templates.npz` was the cause of rooks/queens read as other types; it was deleted (defaults are restored automatically).
  * Worker loop is wrapped in try/except (one bad frame can no longer kill scanning); a stale locked region falls back to auto-detect; engine hiccups are retried; resync prefers a history-consistent board (`_known` only used when <= 8 squares differ).

## Update (Dec 2026, round 10 - "never ask the user to rescan")
- **Overlay is invisible to screen recordings AND to our own capture** (`ui/capture_guard.py` excludes every window, overlay included, via WDA_EXCLUDEFROMCAPTURE; `Overlay.showEvent` re-applies it each show). `Overlay.capture_hidden` tells the worker that tints/badge need no un-blending; the un-blend path stays as a fallback if Windows refuses the flag. Proof: `tools/overlay_capture_test.py` (includes a control run).
- **Speed**: Stockfish think default 150 ms (x1.0-1.4 with rating), MultiPV 4, engine warm-up on start, forced move answered instantly, scan interval 70 ms (50 ms while a move is shown). Measured opponent-move -> suggestion on a replayed screen: ~370 ms (was ~1.3 s). `tools/e2e_latency.py`.
- **Auto-recovery** (`service.py`): watchdog escalates while status is syncing/turn_unknown (2.5 s tracker reset, 6 s re-detect board, 12 s forget history + reload shapes); unknown turn is guessed as "ours" after 1.2 s; board kept through blank frames (page reload / connection loss) and re-detected every ~0.7 s instead of dropping the region; dead screen-grab handles are rebuilt; the worker loop is supervised (restarts itself); corrupt `templates.npz` falls back to the defaults; GUI exceptions go to `%APPDATA%/AlienBot/crash.log`. Board refine only accepts small corrections (a crop that catches part of a moved board used to shift the region by a whole cell).
- **Tracker**: after any jump (lag, freeze, many plies at once) `_from_history` rebuilds the position keeping known types for pieces that did not move and assigning the moved pieces' types by silhouette score (Hungarian); among several legal explanations of the same screen the silhouettes pick the real one (`_path_score`). RESYNC_FRAMES 4.
- Test tools: `tools/sim_game.py` (random games with lag, drags, junk frames; counts failures), `tests/test_lag.py`.

## Update (Dec 2026, round 11 - Elo range and per-step profiles)
- Elo selector = opponent rating, 400..3500 in 100 steps (3500 ~ Stockfish ceiling). `engine/stockfish.py:profile_for(elo)` gives every step its own aggression (1.0 -> 0 at ~3000), min accuracy (92 -> 99.5), think multiplier (1 -> 2x) and MultiPV (5 -> 2). `tools/elo_check.py` prints the per-step behaviour (400 vs 2000 differ in ~32% of positions).
- Net: 25 buckets (400..2800), trained on both local Lichess dumps (`train.prepare` takes several files; 1.72M samples, top-1 ~0.40, val loss 2.096). Checkpoint config stores `buckets`; v1 nets (15 buckets) still load, elo is clamped. Old net: `models/alienbot_v1_backup.pt` (not shipped). `tools/elo_net_check.py`.
- Settings: `user_color` ("auto"|"white"|"black") overrides the detected side (Capture page).

## Update (Dec 2026, round 12 - Auto-play)
- `alienbot/autoplay.py`: `square_center` (same mapping as `Overlay._cell`), `Mouse` (SendInput absolute coords => independent of pointer speed / acceleration; position read back and pinned), `play_move` (glide, click start square, click end square, twice on promotion). Aborts when the user moves the real mouse, when the position changes, or on Esc (Esc also switches auto-play off).
- `CaptureWorker._autoplay_tick/_autoplay_run`: one attempt per position on its own thread, up to 3 tries; retries click the destination FIRST (the first try may have left the piece selected; re-clicking it would deselect). Settings `autoplay`, `autoplay_overlay` (show move colours while auto-play is on, default off), `autoplay_speed`.
- Tests: `tools/autoplay_test.py` (real pointer on a test board, 194 checks over pointer speeds 1/6/10/20, accel on/off, speeds, both colours, promotion, takeover/cancel), `tools/e2e_autoplay.py [black] [flaky]` (whole worker + click-to-move fake GUI), `tests/test_autoplay.py`.

## Update (Dec 2026, round 13 - UI overhaul, visuals only)
- Logo: chess pawn outline + two alien horns, one gradient stroke (light -> deep accent of the scheme), no fill (`ui/icons.py:draw_logo`, `widgets.LogoMark`: draws itself on first show, horns wobble on hover, About page breathes). `tools/make_icon.py` regenerates `assets/alienbot.ico/png`; `tools/icon_sheet.py` previews all icons.
- Icons are painted as live vectors (`icons.paint`), never scaled bitmaps (the old 2x pixmaps were what looked pixelated); new icon set (play, capture, brush, smooth tanh-toothed gear, info, fullscreen/restore ...).
- Full screen: F11 / title-bar button / double-click title bar; bottom-right size grip; content column capped at 1260 px; leaving full screen is automatic when collapsing to the pill.
- Custom `Slider` (hand-painted, fixes the clipped scan-interval handle) and pill-shaped `Segmented` with a sliding highlight (also used for the monitor picker instead of the rectangular combo box).
- Move engine is always Stockfish (selector, "Reload model" and the net info removed; `Settings.load` forces `engine="stockfish"`). About page carries "(c) 2026 Bora Goren".
- Animations: window fade-in, `FadeStack` page switch with staggered card fade-in (`widgets.cascade`), animated sidebar highlight, slider/toggle/segment motion.

## Update (Dec 2026, round 14 - History tab, additive only)
- New package `alienbot/history/` (listens to worker states, never feeds anything back; nothing in capture/engine/service/config changed):
  `recorder.py` (state stream -> games; start position / new game / mate / board gone for 45 s ends a game; lag jumps of <=3 plies explained by legal moves; <4 plies discarded), `store.py` (one JSON per game in `%APPDATA%/AlienBot/history/`, own `prefs.json`), `analysis.py` (Stockfish 110 ms/position on its own low-priority 1-thread engine, paused while a game is live; chess.com-style grades Brilliant/Great/Best/Excellent/Good/Book/Inaccuracy/Mistake/Miss/Blunder from win% loss, lichess-style accuracy, estimated rating, phases, opening from `engine/openings.py`), `pieces.py` (real piece art cut out of the user's own screen via `extract_sprites` + built-in flat vector fallback), `controller.py` (Qt glue, analysis queue).
- UI: `ui/history_page.py` (list + review: board with eval bar, eval graph, move list, nav buttons/keys, flip, rename opponent; `attach_customization` adds the "Review board" card - piece set, board colours, badges, arrows - to the Customization tab), `ui/review_widgets.py`, `ui/badges.py` (vector move badges). The History tab sits after Capture in `main_window.TABS` (index 2; Capture must stay index 1). Hooks in `main_window.py`: create `HistoryController`, `history.feed(st)` in `on_state`, `history.flush()` in `quit`.
- Opponent name is not read from the screen (no OCR); it is "Opponent" and can be renamed by clicking the name above the board.
- Tests: `tests/test_history.py`; `tools/history_sim.py` (reader+tracker+recorder on lagging synthetic games), `tools/history_shots.py` (renders the tab to PNGs).

## Update (Dec 2026, round 15)
- App renamed in the UI to **Chess Alien** (data folder / package stay `AlienBot` / `alienbot`). Default rating 3500 (schema 4 moves old 2500 defaults). Settings: "Thinking time" removed; **random delay** min/max seconds (0..500, default 0/0; `service.py` holds the suggestion back per position and autoplay with it) and **Hide from screenshots and screen sharing** (`hide_from_capture`, `capture_guard.set_enabled`; off => overlay un-blend path in the worker is used).
- History pieces are always chess.com: bundled set `alienbot/assets/pieces` (+ `meta.json` = source square size) is replaced per piece by captures from the live board only when the board shows them >=15% larger (`history/pieces.py`, 256 px canvas, crisp Lanczos). chess.com refuses scripted downloads (403), so nothing is downloaded. `pieces.shared()` is also used by the Customization highlight preview. Move badges are the supplied PNGs in `assets/badges`.
- Recorder: restart / board-lost mid-game RESUMES the newest unfinished game (<=30 min, <=8 plies, pruned+budgeted `explain`) instead of creating a second record; Export is a menu (PGN/JSON/CSV).

## Update (Dec 2026, round 16 - value inputs, About animation, cross-platform)
- Every numeric setting is a `widgets.ValueSlider` (smooth gliding `Slider` + typing box `NumberEdit`; Enter commits, value is snapped/clamped): scan interval, opacity, random delay min/max, aggression, new **Auto-play speed**. `EloSlider`'s big number is also a typing box (snaps to 100s). Sliders ignore the wheel unless focused (page scrolls instead).
- Sidebar selected tab: darker curved base (full rounded shape in `accent_dark` under the lifted face) instead of a flat strip.
- About logo: after the draw-in, the stroke gradient slides top-left -> bottom-right (light -> dark accent, reflect spread; `LogoMark(flow=True)`, `icons.draw_logo(phase=)`). Copyright is "(c) 2026 tailsbora".
- Taskbar/desktop icon: `app.set_app_identity()` (explicit AppUserModelID, otherwise Windows shows the Python icon), app-wide window icon, shortcut icon refreshed.
- Mac/Linux: data dir per OS (`config._default_app_dir`), launch-at-login (LaunchAgent / autostart .desktop), Stockfish lookup (bundled executable, PATH, apt/brew paths), auto-play via `pynput` (`autoplay._PynputMouse`; X11 only on Linux, Accessibility permission on macOS), `os.nice`, stale single-instance lock recovery, Hide falls back to minimise without a system tray. `run.sh` / `run.command`. NOT done off Windows: hiding our windows from screen capture (the un-blend fallback is used) - untested on real Mac/Linux.
- Licence: project is **GPL v3** (python-chess is GPL v3, so distribution requires it). `LICENSE` = notice + full GPLv3 text; `THIRD_PARTY_NOTICES.md` lists components. Open items before public release: replace chess.com piece art / badge PNGs with freely licensed ones, packaging, real Mac/Linux testing.
