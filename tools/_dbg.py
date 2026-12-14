import sys, tools.sim_game as sg
import alienbot.capture.tracker as T
orig = T.Tracker.update
def upd(self, cells, ignore=None):
    st = orig(self, cells, ignore)
    return st
T.Tracker.update = upd
seed = int(sys.argv[1]); fl = bool(int(sys.argv[2]))
orig_reset = T.Tracker.reset
def rs(self):
    print("RESET dbg:", self.dbg, "known" , self._known.fen() if self._known else None, "board", self.board.fen() if self.board else None, "miss", self._miss, flush=True)
    orig_reset(self)
T.Tracker.reset = rs
print(sg.run_game(seed, fl))
