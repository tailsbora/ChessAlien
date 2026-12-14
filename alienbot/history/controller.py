"""Glue between the app and the history package: listens to the worker's states, records games, analyses them in the
background and tells the History tab when something changed. It never writes back into the worker or the settings."""
from __future__ import annotations

import os
import time

from PySide6.QtCore import QObject, QTimer, Signal

from . import store
from .analysis import Analyzer
from .pieces import SpriteCapturer, shared
from .recorder import Recorder


class HistoryController(QObject):
    gamesChanged = Signal()
    progress = Signal(str, float)  # game id, 0..1
    analysed = Signal(str, str)  # game id, error ("" = ok)
    piecesChanged = Signal()
    prefsChanged = Signal()
    _finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.games: list[store.GameRecord] = store.load_all()
        self.prefs = store.load_prefs()
        self.pieces = shared()
        self.recorder = Recorder(on_saved=self._saved, on_started=self._started, last_game=lambda: self.games[0] if self.games else None)
        self.sprites = SpriteCapturer(on_new=self._sprites_changed)
        self._queue: list[str] = []
        self._worker: Analyzer | None = None
        self.progress_of: dict[str, float] = {}
        self._finished.connect(self._next_safe)
        self._tick = QTimer(self)
        self._tick.timeout.connect(lambda: self.recorder.tick(time.time()))
        self._tick.start(5000)
        for g in self.games:  # finish what an earlier run left unanalysed
            if g.analysis is None:
                self.queue(g.id)

    # ------------------------------------------------------------------ feed
    def feed(self, st: dict):
        """Called for every worker state message. Must never raise into the UI."""
        try:
            now = time.time()
            self.recorder.feed(st, now)
            self.sprites.maybe(st, now)
        except Exception:
            pass

    def flush(self):
        try:
            self.recorder.flush(time.time())
        except Exception:
            pass
        if self._worker is not None:
            self._worker.cancel()

    # ------------------------------------------------------------------ games
    def get(self, gid: str):
        return next((g for g in self.games if g.id == gid), None)

    def _started(self, rec):
        """A cut-off game was resumed: stop analysing the old, shorter version."""
        if self._worker is not None and getattr(self._worker.rec, "id", None) == rec.id:
            self._worker.cancel()
        if rec.id in self._queue:
            self._queue.remove(rec.id)

    def _saved(self, rec: store.GameRecord):
        if any(g is rec for g in self.games):  # a resumed game is already in the list
            self.games.sort(key=lambda g: g.started, reverse=True)
            self.gamesChanged.emit()
            self.queue(rec.id)
            return
        self.games.insert(0, rec)
        self.gamesChanged.emit()
        self.queue(rec.id)

    def delete(self, gid: str):
        g = self.get(gid)
        if g is None:
            return
        if gid in self._queue:
            self._queue.remove(gid)
        g.delete()
        self.games = [x for x in self.games if x.id != gid]
        self.gamesChanged.emit()

    def rename_opponent(self, gid: str, name: str):
        g = self.get(gid)
        if g is not None:
            g.opponent = name.strip()
            g.save()
            self.gamesChanged.emit()

    # ------------------------------------------------------------------ analysis queue
    def queue(self, gid: str):
        g = self.get(gid)
        if g is None or g.analysis is not None or gid in self._queue or (self._worker is not None and self._worker.is_alive() and getattr(self._worker.rec, "id", None) == gid):
            return
        self._queue.append(gid)
        self.progress_of[gid] = 0.0
        self._next()

    def _next(self):
        if self._worker is not None and self._worker.is_alive():
            return
        while self._queue:
            g = self.get(self._queue.pop(0))
            if g is None or g.analysis is not None:
                continue
            self._worker = Analyzer(g, self._on_progress, self._on_done, busy=lambda: self.recorder.active)
            self._worker.start()
            return

    def _on_progress(self, rec, frac):  # worker thread
        self.progress_of[rec.id] = frac
        self.progress.emit(rec.id, frac)

    def _on_done(self, rec, result, err):  # worker thread
        if result is not None:
            rec.analysis = result
            try:
                rec.save()
            except OSError:
                pass
        self.progress_of.pop(rec.id, None)
        self.analysed.emit(rec.id, err)
        self._finished.emit()

    def _next_safe(self):
        self._worker = None
        self._next()

    # ------------------------------------------------------------------ appearance
    def set_pref(self, key: str, value):
        self.prefs[key] = value
        try:
            store.save_prefs(self.prefs)
        except OSError:
            pass
        self.prefsChanged.emit()

    def _sprites_changed(self):
        self.pieces.reload()
        self.piecesChanged.emit()

    def recapture_pieces(self):
        """Delete the sprites cut from the screen (the bundled chess.com set stays); the next game watched captures them again."""
        from .pieces import SPRITE_DIR

        try:
            for f in os.listdir(SPRITE_DIR):
                if f.endswith(".png") or f == "meta.json":
                    os.remove(os.path.join(SPRITE_DIR, f))
        except OSError:
            pass
        self.sprites._last = 0.0
        self.pieces.reload()
        self.piecesChanged.emit()
