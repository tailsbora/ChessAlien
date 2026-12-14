"""Screen grabbing (mss) + mapping between physical pixels (mss) and Qt logical coordinates."""
from __future__ import annotations

import mss
import numpy as np


class Grabber:
    """Must be created and used from a single thread (mss uses thread-local GDI handles)."""

    def __init__(self):
        self.sct = mss.mss()

    def monitors(self) -> list[dict]:
        return list(self.sct.monitors)  # [0]=virtual, 1..n real

    def grab(self, monitor: int = 1, region: tuple[int, int, int, int] | None = None) -> np.ndarray:
        """Return RGB array. region=(x,y,w,h) in *absolute* physical px; None = whole monitor."""
        mons = self.sct.monitors
        mon = mons[monitor if 0 < monitor < len(mons) else 1]
        if region is None:
            box = mon
        else:
            x, y, w, h = region
            box = {"left": int(x), "top": int(y), "width": int(w), "height": int(h)}
        shot = self.sct.grab(box)
        arr = np.frombuffer(shot.bgra, dtype=np.uint8).reshape(shot.height, shot.width, 4)
        return arr[..., [2, 1, 0]].copy()

    def close(self):
        try:
            self.sct.close()
        except Exception:
            pass
