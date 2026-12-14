"""Background worker: grab screen -> read board -> track game -> ask the network -> emit UI state."""
from __future__ import annotations

import os
import random
import shutil
import threading
import time

import chess
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from .capture.board_detect import find_board
from .capture.pieces import CELL, PieceReader, square_of
from .capture.screen import Grabber
from .capture.tracker import Tracker
from .config import TEMPLATES_PATH
from .engine.infer import Brain, Suggestion
from .engine.openings import book_move
from .engine.stockfish import StockfishBrain

DEFAULT_TEMPLATES = os.path.join(os.path.dirname(__file__), "capture", "default_templates.npz")


def unblend(img512: np.ndarray, tints: dict, flipped: bool) -> np.ndarray:
    """Remove our own overlay tint from the captured board (exact: we know colour + alpha)."""
    if not tints:
        return img512
    out = img512.astype(np.float32)
    for sq, (rgb, a) in tints.items():
        f, r = chess.square_file(sq), chess.square_rank(sq)
        col, row = (7 - f, r) if flipped else (f, 7 - r)
        sl = (slice(row * CELL, (row + 1) * CELL), slice(col * CELL, (col + 1) * CELL))
        out[sl] = np.clip((out[sl] - a * np.array(rgb, np.float32)) / max(1e-3, 1.0 - a), 0, 255)
    return out.astype(np.uint8)


class CaptureWorker(QThread):
    stateChanged = Signal(dict)
    regionFound = Signal(int, int, int)
    framePreview = Signal(QImage)
    message = Signal(str)
    autoplayOff = Signal()  # Esc pressed during an auto-played move: the UI switches the toggle off

    def __init__(self, settings, overlay_probe, parent=None):
        """overlay_probe: callable returning (tints dict, badge square|None) - read from the GUI thread state."""
        super().__init__(parent)
        self.S = settings
        self.probe = overlay_probe
        self._stop = False
        self.scanning = False
        self._detect = False
        self._reset = False
        self._lock = threading.Lock()
        self._ap_busy = False
        self._ap_live = None  # fen of the position we may auto-play right now (None = do not click)
        self._ap_fen = None
        self._ap_tries = 0
        self._ap_next = 0.0
        self.mouse = None  # injectable for tests

    # ---- thread-safe controls
    def stop(self):
        self._stop = True

    def set_scanning(self, on: bool):
        self.scanning = on
        if not on:
            self._reset = True

    def request_detect(self):
        self._detect = True

    def request_reset(self):
        self._reset = True

    def reload_templates(self):
        self._reload = True

    def opponent_ready(self):
        self.awaiting_opponent = False

    def request_reload_model(self):
        self._reload_model = True

    # ---- main loop
    def run(self):
        """Supervisor: the scanning loop is restarted if anything outside a single frame ever kills it."""
        while not self._stop:
            try:
                self._run_loop()
                return
            except Exception as e:
                import traceback

                self._trace("FATAL " + traceback.format_exc().replace("\n", " | "))
                self.message.emit(f"worker restarted: {e}")
                time.sleep(1.0)

    def _run_loop(self):
        if not os.path.exists(TEMPLATES_PATH) and os.path.exists(DEFAULT_TEMPLATES):
            os.makedirs(os.path.dirname(TEMPLATES_PATH), exist_ok=True)
            shutil.copyfile(DEFAULT_TEMPLATES, TEMPLATES_PATH)
        tentative = False
        if not self.S.region_locked:
            # try the last known board position first (validated on the very first frame); else auto-detect
            self.S.region = list(self.S.last_region) if len(self.S.last_region) == 3 else []
            tentative = bool(self.S.region)
        try:  # never fight the browser for CPU: single-threaded numeric libs, low priority
            import cv2

            cv2.setNumThreads(1)
            import torch

            torch.set_num_threads(1)
        except Exception:
            pass
        grab = Grabber()
        reader = self._load_reader()
        tracker = Tracker(reader)
        brain = Brain()
        sf = StockfishBrain(think_ms=self.S.think_ms) if self.S.engine == "stockfish" else None
        self.awaiting_opponent = bool(self.S.ask_opponent)  # ask at launch, before any suggestion
        was_start = False
        delay_fen, delay_until = None, 0.0
        self._reload = False
        self._reload_model = False
        model_mtime = self._mtime(brain)
        last_emit: dict = {}
        last_detect = 0.0
        last_refine = 0.0
        prev_small = None
        prev_cells = None
        prev_tints = None
        last_preview = 0.0
        bad = 0
        cache_key = None
        cache_sugg = None
        cache_book = ""
        held: dict | None = None  # last "your move" state: kept on screen while a piece is lifted / dragged
        held_since = 0.0
        unchanged_frames = 0
        grab_err = 0
        stall_since: float | None = None  # when the worker last made progress (not "syncing"/"searching"/"turn unknown")
        stall_level = 0
        unk_since: float | None = None
        try:
            while not self._stop:
                try:
                    t0 = time.time()
                    if self._reload:
                        self._reload = False
                        reader = self._load_reader()
                        prev_cells = None
                        tracker.reader = reader
                    if self._reload_model or self._mtime(brain) != model_mtime:
                        self._reload_model = False
                        model_mtime = self._mtime(brain)
                        try:
                            brain = Brain()
                            cache_key = None
                        except Exception as e:
                            self.message.emit(f"model reload failed: {e}")
                    want_flip = {"white": False, "black": True}.get(getattr(self.S, "user_color", "auto"))
                    if want_flip != tracker.force_flipped:  # the user changed "Your colour": re-read the board that way
                        tracker.force_flipped = want_flip
                        self._reset = True
                    if self._reset:
                        self._reset = False
                        tracker.reset()
                        cache_key = None
                        self._emit(last_emit, {"status": "idle" if not self.scanning else "syncing", "board": None, "sugg": None})
                    if not self.scanning:
                        time.sleep(0.1)
                        continue

                    region = list(self.S.region) if len(self.S.region) == 3 else None
                    try:
                        if region is None or self._detect:
                            if time.time() - last_detect < 1.5 and not self._detect:
                                time.sleep(0.1)
                                continue
                            last_detect = time.time()
                            self._detect = False
                            mons = grab.monitors()
                            n = len(mons) - 1
                            order = [self.S.monitor] + [m for m in range(1, n + 1) if m != self.S.monitor]
                            found = None
                            for mi in order:
                                if not 0 < mi < len(mons):
                                    continue
                                full = grab.grab(mi)
                                r = find_board(full, down=3)
                                if r is not None:
                                    found = (mi, mons[mi], r)
                                    break
                            if found is None:
                                self._emit(last_emit, {"status": "searching", "board": None, "sugg": None})
                                continue
                            mi, mon, r = found
                            self.S.monitor = mi
                            self.S.region = [mon["left"] + r.x, mon["top"] + r.y, r.size]
                            region = list(self.S.region)
                            self.S.last_region = list(region)
                            self.regionFound.emit(*region)  # keep tracker state: same game may just have moved on screen
                        x, y, size = region
                        if not self.S.region_locked and time.time() - last_refine > 8.0:
                            last_refine = time.time()
                            pad = max(12, int(0.10 * size))
                            mon = grab.monitors()[self.S.monitor]
                            px, py = max(mon["left"], x - pad), max(mon["top"], y - pad)
                            pimg = grab.grab(self.S.monitor, (px, py, size + 2 * pad + (x - px), size + 2 * pad + (y - py)))
                            rr = find_board(pimg, min_cell=max(20, size // 8 - 8), max_cell=size // 8 + 8, down=2)
                            # only a SMALL correction is a refinement; a big jump means the crop shows something else (e.g. the
                            # board moved and the crop catches part of it): the bad-frame path + full detection handle that
                            tol = max(4, int(0.03 * size))
                            if (
                                rr is not None
                                and max(abs(px + rr.x - x), abs(py + rr.y - y)) <= tol
                                and abs(rr.size - size) <= tol
                                and (abs(px + rr.x - x) > 1 or abs(py + rr.y - y) > 1 or abs(rr.size - size) > 3)
                            ):
                                x, y, size = px + rr.x, py + rr.y, rr.size
                                region = [x, y, size]
                                self.S.region = region
                                self.S.last_region = list(region)
                                self.regionFound.emit(*region)
                        img = grab.grab(self.S.monitor, (x, y, size, size))
                        grab_err = 0
                    except Exception as e:  # screen grab can fail transiently (secure desktop, lock screen, display change)
                        grab_err += 1
                        self.message.emit(f"capture error: {e}")
                        if grab_err >= 3:  # the capture handles may be dead (sleep / resolution change): build new ones
                            grab_err = 0
                            try:
                                grab.close()
                            except Exception:
                                pass
                            grab = Grabber()
                            self.S.region = [] if not self.S.region_locked else self.S.region
                        time.sleep(0.4)
                        continue

                    import cv2

                    img512 = cv2.resize(img, (CELL * 8, CELL * 8), interpolation=cv2.INTER_AREA)
                    tints, badge = self.probe()
                    img512 = unblend(img512, tints, tracker.flipped)
                    small = cv2.resize(img512, (64, 64), interpolation=cv2.INTER_AREA).astype(np.int16)
                    if (
                        prev_small is not None
                        and prev_cells is not None
                        and prev_tints == tints
                        and float(np.abs(small - prev_small).mean()) < 0.35
                    ):
                        cells = prev_cells  # nothing changed on screen: skip the expensive analysis
                    else:
                        cells = reader.read(img512)
                        prev_small, prev_cells, prev_tints = small, cells, dict(tints)

                    # does it still look like a board? (two alternating square colours, most cells matching their class)
                    par = {0: [], 1: []}
                    for r in range(8):
                        for c in range(8):
                            par[(r + c) % 2].append(np.array(cells[r][c].bg))
                    m0, m1 = np.median(np.array(par[0]), axis=0), np.median(np.array(par[1]), axis=0)
                    fit = sum(np.linalg.norm(v - m0) < 28 for v in par[0]) + sum(np.linalg.norm(v - m1) < 28 for v in par[1])
                    if np.linalg.norm(m0 - m1) < 14 or fit < 40:
                        if tentative:  # remembered position was wrong: detect straight away
                            tentative = False
                            self.S.region = []
                            last_detect = 0.0
                            continue
                        bad += 1
                        if bad % 6 == 0:
                            self._detect = True  # board probably moved / page reloading: look for it right now (region is kept)
                        if bad >= 40:  # ~5 s of nothing sensible: a stale (even manually locked) region must not block auto-detection
                            bad = 0
                            self.S.region = []
                            self.S.region_locked = False
                        if bad >= 8 or self.S.region == []:
                            self._emit(last_emit, {"status": "searching", "board": None, "sugg": None})
                        time.sleep(0.12)
                        continue
                    bad = 0
                    if tentative:
                        tentative = False
                        self.regionFound.emit(*region)

                    st = tracker.update(cells, {badge} if badge is not None else set())
                    tk = (st.holding, st.synced, st.my_turn, st.new_move)
                    if os.environ.get("ALIENBOT_TRACE") and tk != getattr(self, "_tk", None):
                        self._tk = tk
                        try:
                            with open(os.environ["ALIENBOT_TRACE"], "a", encoding="utf-8") as fh:
                                if tracker.dbg:
                                    fh.write(f"{time.time():.2f}\tDBG {tracker.dbg.replace(chr(10), '/')}\n")
                                    tracker.dbg = ""
                                fh.write(f"{time.time():.2f}\ttrack hold={st.holding} sync={st.synced} myturn={st.my_turn} new={st.new_move} count={tracker._count} noise={tracker._noise}\n")
                        except OSError:
                            pass
                    # mid-game start without a visible last-move highlight: don't wait for a move, assume it is our turn
                    # (a wrong guess is corrected by the tracker the moment the real next move shows up)
                    if st.board is not None and st.synced and not st.turn_known:
                        unk_since = unk_since or time.time()
                        if time.time() - unk_since > 1.2 and not st.board.is_game_over():
                            tracker.board.turn = st.my_color
                            tracker.turn_known = True
                            unk_since = None
                            continue
                    else:
                        unk_since = None
                    sugg = None
                    book = ""
                    status = "syncing"
                    my_state = None
                    if st.board is not None and st.synced:
                        is_start = st.board.board_fen() == chess.STARTING_BOARD_FEN and st.board.turn == chess.WHITE
                        if is_start and not was_start and self.S.ask_opponent:
                            self.awaiting_opponent = True
                        was_start = is_start
                        if self.awaiting_opponent:
                            status = "need_opponent"
                        elif not st.turn_known:
                            status = "turn_unknown"
                        elif not st.my_turn:
                            status = "opponent"
                        else:
                            if self.S.engine == "stockfish" and sf is None:
                                sf = StockfishBrain(think_ms=self.S.think_ms)
                            engine = sf if (self.S.engine == "stockfish" and sf is not None and sf.ready) else brain
                            if sf is not None:
                                sf.think_ms = self.S.think_ms
                            if not engine.ready:
                                status = "no_model"
                            else:
                                status = "mymove"
                                key = (st.board.fen(), self.S.elo, round(self.S.humanize, 2), self.S.engine, self.S.opening)
                                base = {
                                    "status": "mymove", "board": st.board.board_fen(), "fen": st.board.fen(),
                                    "flipped": st.flipped, "my_color": st.my_color, "region": region, "size": size,
                                }
                                if key != cache_key:
                                    sg, bk = None, ""
                                    bm = book_move(st.board, self.S.opening) if self.S.opening != "auto" else None
                                    if bm is not None:
                                        sg, bk = Suggestion(bm[0], 100.0, bm[0], 1.0, "Book"), bm[1]
                                    else:
                                        full = engine.suggest(st.board, self.S.elo, self.S.humanize)
                                        sg = full  # one full-strength search per position; shown once, never swapped
                                    if sg is not None or st.board.is_game_over():  # an engine hiccup is retried, never cached
                                        cache_key, cache_sugg, cache_book = key, sg, bk
                                sg, book = (cache_sugg, cache_book) if key == cache_key else (None, "")
                                if sg is None and not st.board.is_game_over():
                                    status = "syncing"
                                elif sg is not None:
                                    sugg = (sg.move.from_square, sg.move.to_square, sg.percent, sg.move.uci(), sg.eval)
                                    my_state = dict(base, sugg=sugg, book=book)
                                else:
                                    status = "gameover"
                    elif st.board is not None:
                        status = "syncing"
                    # ---- optional random offset before the move is shown (Settings: min..max seconds, 0..0 = off)
                    dlo, dhi = sorted((max(0, int(self.S.delay_min_s)), max(0, int(self.S.delay_max_s))))
                    if my_state is not None and dhi > 0:
                        if my_state["fen"] != delay_fen:
                            delay_fen, delay_until = my_state["fen"], time.time() + random.uniform(dlo, dhi)
                        if time.time() < delay_until:
                            my_state, status, sugg = None, "opponent", None
                    elif my_state is None:
                        pass
                    # ---- watchdog: never leave the user stuck, escalate until the board is being followed again
                    if status in ("syncing", "turn_unknown") and my_state is None:
                        stall_since = stall_since or time.time()
                        stalled = time.time() - stall_since
                        want = 1 if stalled > 2.5 else 0
                        want = 2 if stalled > 6.0 else want
                        want = 3 if stalled > 12.0 else want
                        if want > stall_level:
                            stall_level = want
                            reader.clear_cache()
                            prev_cells = prev_small = None
                            cache_key = None
                            tracker.reset()
                            tracker._pending, tracker._count = None, 0
                            if want >= 2:  # board may have moved / been resized: look for it again
                                self._detect = True
                                last_detect = 0.0
                            if want >= 3:  # forget history, reload piece shapes from scratch
                                tracker._known = None
                                self._reload = True
                                stall_since, stall_level = time.time(), 0
                            self._trace(f"watchdog level {want} after {stalled:.1f}s status={status}")
                    else:
                        stall_since, stall_level = None, 0
                    if my_state is not None:
                        held, held_since = my_state, time.time()
                    elif (
                        held is not None
                        and st.board is not None
                        and st.board.fen() == held["fen"]
                        and time.time() - held_since < 20.0
                        and not st.synced
                    ):
                        # a piece of ours is picked up / dragged: the position has not changed, keep showing the move
                        my_state = held
                    else:
                        held = None
                    self._autoplay_tick(my_state, st, region)
                    if my_state is not None:
                        self._emit(last_emit, my_state)
                    else:
                        self._emit(
                            last_emit,
                            {
                                "status": status,
                                "board": st.board.board_fen() if st.board else None,
                                "fen": st.board.fen() if st.board else None,
                                "flipped": st.flipped,
                                "sugg": sugg,
                                "book": "",
                                "my_color": st.my_color,
                                "region": region,
                                "size": size,
                            },
                        )
                    if time.time() - last_preview > 1.0:
                        last_preview = time.time()
                        h, w, _ = img512.shape
                        qi = QImage(img512.data, w, h, 3 * w, QImage.Format_RGB888).copy()
                        self.framePreview.emit(qi)
                    dt = time.time() - t0
                    if dt > 0.25 and os.environ.get("ALIENBOT_TRACE"):
                        try:
                            with open(os.environ["ALIENBOT_TRACE"], "a", encoding="utf-8") as fh:
                                fh.write(f"{time.time():.2f}\tslow iteration {dt:.2f}s status={last_emit.get('status')}\n")
                        except OSError:
                            pass
                    # polite polling: nothing to see while we wait for the user to move -> look less often
                    # while the highlight is showing we must notice the drop immediately (cheap frame diff only)
                    iv = min(self.S.interval_ms / 1000.0, 0.07)
                    if last_emit.get("status") == "mymove":
                        iv = min(iv, 0.05)
                    time.sleep(max(0.02, iv - dt))
                except Exception as e:  # one bad frame / engine glitch must never kill the worker for good
                    import traceback
                    tp = os.environ.get("ALIENBOT_TRACE")
                    if tp:
                        try:
                            with open(tp, "a", encoding="utf-8") as fh:
                                fh.write("EXC " + traceback.format_exc().replace("\n", " | ") + "\n")
                        except OSError:
                            pass
                    self.message.emit(f"worker error: {e}")
                    tracker.reset()
                    cache_key = None
                    time.sleep(0.2)
        finally:
            grab.close()
            if sf is not None:
                sf.close()

    # ---- auto-play
    def _autoplay_tick(self, my_state, st, region):
        """Start a mouse move for the suggestion in `my_state` (once per position, retried a few times if the board
        did not change). The move runs on its own thread; `_ap_live` lets it stop the instant the position changes."""
        if not getattr(self.S, "autoplay", False) or my_state is None or not my_state.get("sugg") or st.board is None:
            self._ap_live = None
            if my_state is None:
                self._ap_fen = None
            return
        fen = my_state["fen"]
        self._ap_live = fen
        now = time.time()
        if fen != self._ap_fen:
            self._ap_fen, self._ap_tries, self._ap_next = fen, 0, now + 0.12  # tiny settle delay: the board must be stable
        if self._ap_busy or self._ap_tries >= 3 or now < self._ap_next:
            return
        frm, to, _pct, uci = my_state["sugg"][:4]
        promo = len(uci) == 5
        self._ap_tries += 1
        self._ap_busy = True
        reg, flipped, speed = list(region), bool(my_state["flipped"]), float(getattr(self.S, "autoplay_speed", 1.0))
        threading.Thread(target=self._autoplay_run, args=(fen, reg, flipped, frm, to, promo, speed, self._ap_tries > 1), daemon=True).start()

    def _autoplay_run(self, fen, region, flipped, frm, to, promo, speed, retry=False):
        from .autoplay import Mouse, play_move

        try:
            m = self.mouse or Mouse()
            res = play_move(m, region, flipped, frm, to, promo, cancel=lambda: self._ap_live != fen or not self.S.autoplay, speed=speed, retry=retry)
            self._trace(f"autoplay {chess.square_name(frm)}{chess.square_name(to)} try {self._ap_tries}: {res}")
            if res.endswith("escape"):
                self.S.autoplay = False
                self.S.save()
                self.autoplayOff.emit()
            elif res.startswith("aborted") and "mouse moved" in res:
                self._ap_tries = 3  # the user took the mouse: do not fight for this position
            self._ap_next = time.time() + 1.6  # give the board time to show the move before a retry
        except Exception as e:
            self._trace(f"autoplay error {e}")
            self._ap_next = time.time() + 1.6
        finally:
            self._ap_busy = False

    @staticmethod
    def _load_reader() -> PieceReader:
        """Piece reader from the learned templates; a corrupt / unreadable file is replaced by the defaults."""
        for path in (TEMPLATES_PATH, DEFAULT_TEMPLATES):
            if os.path.exists(path):
                try:
                    rd = PieceReader(path)
                    rd.learned_path = TEMPLATES_PATH
                    return rd
                except Exception:
                    if path == TEMPLATES_PATH:
                        try:
                            os.remove(TEMPLATES_PATH)
                        except OSError:
                            pass
        rd = PieceReader()
        rd.learned_path = TEMPLATES_PATH
        return rd

    @staticmethod
    def _trace(msg: str):
        tp = os.environ.get("ALIENBOT_TRACE")
        if tp:
            try:
                with open(tp, "a", encoding="utf-8") as fh:
                    fh.write(f"{time.time():.2f}\t{msg}\n")
            except OSError:
                pass

    @staticmethod
    def _mtime(brain):
        try:
            return os.path.getmtime(brain.path)
        except OSError:
            return 0.0

    def _emit(self, last: dict, new: dict):
        if new != last:
            tp = os.environ.get("ALIENBOT_TRACE")
            if tp:  # debugging aid: one line per state change
                try:
                    with open(tp, "a", encoding="utf-8") as f:
                        f.write(f"{time.time():.2f}\t{new.get('status')}\t{new.get('fen')}\t{new.get('flipped')}\t{(new.get('sugg') or ['','','',''])[3]}\n")
                except OSError:
                    pass
            last.clear()
            last.update(new)
            self._last_state = dict(new)
            self.stateChanged.emit(dict(new))
