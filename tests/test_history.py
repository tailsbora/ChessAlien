import chess
import cv2
import pytest

from alienbot.history import analysis as an
from alienbot.history import store
from alienbot.history.pieces import ALL_KEYS, extract_sprites
from alienbot.history.recorder import Recorder, explain


@pytest.fixture(autouse=True)
def tmp_hist(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HIST_DIR", str(tmp_path / "history"))
    monkeypatch.setattr(store, "PREFS_PATH", str(tmp_path / "history" / "prefs.json"))


def st(board: chess.Board, status="opponent", mine=True):
    return {"status": status, "fen": board.fen(), "board": board.board_fen(), "my_color": mine, "flipped": False}


def play(rec: Recorder, ucis, t0=100.0, jump=1):
    b = chess.Board()
    rec.feed(st(b), t0)
    t = t0
    for i in range(0, len(ucis), jump):
        for u in ucis[i:i + jump]:
            b.push_uci(u)
        t += 1
        rec.feed(st(b), t)
    return b, t


GAME = "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 c2c3 d7d6".split()


def test_explain_finds_multi_ply_jumps():
    b = chess.Board()
    t = chess.Board()
    for u in GAME[:3]:
        t.push_uci(u)
    path = explain(b, t.fen())
    assert len(path) == 3
    for m in path:
        b.push(m)
    assert b.board_fen() == t.board_fen()  # (a different move order that transposes is just as good)
    assert explain(b, chess.Board("8/8/8/8/8/8/8/K6k w - - 0 1").fen()) is None


def test_game_is_recorded_and_saved_on_new_game():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, GAME)
    assert r.active and not saved
    r.feed(st(chess.Board()), 200.0)  # a fresh start position ends the old game and begins a new one
    assert len(saved) == 1 and saved[0].moves == GAME and saved[0].my_color is True
    assert r.active and r.rec.moves == []
    assert [g.id for g in store.load_all()] == [saved[0].id]


def test_lag_jumps_still_give_every_move():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, GAME, jump=3)
    r.flush(500.0)
    end = chess.Board()
    for u in saved[0].moves:
        end.push_uci(u)
    ref = chess.Board()
    for u in GAME:
        ref.push_uci(u)
    assert len(saved[0].moves) == len(GAME) and end.board_fen() == ref.board_fen()


def test_checkmate_ends_the_game_with_result():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, "f2f3 e7e5 g2g4 d8h4".split())
    assert saved and saved[0].result == "0-1"


def test_short_games_and_board_gone_handling():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, GAME[:2])
    r.feed({"status": "searching", "fen": None}, 1000.0)
    assert not r.active and not saved  # 2 plies: discarded
    r2 = Recorder(on_saved=saved.append)
    play(r2, GAME)
    r2.feed({"status": "searching", "fen": None}, 1000.0)  # board gone for 45 s+
    assert len(saved) == 1 and saved[0].result == "*"


def test_midgame_start_and_unexplainable_position():
    saved = []
    r = Recorder(on_saved=saved.append)
    b = chess.Board()
    for u in GAME[:4]:
        b.push_uci(u)
    r.feed(st(b), 1.0)  # app launched mid game
    assert r.rec.start_fen == b.fen()
    for u in GAME[4:]:
        b.push_uci(u)
        r.feed(st(b), 2.0)
    other = chess.Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1")
    r.feed(st(other), 3.0)
    assert r.active and len(r.rec.moves) == 6  # a single odd frame is ignored
    r.feed(st(other), 4.0)
    assert len(saved) == 1 and saved[0].start_fen == chess.Board(saved[0].start_fen).fen()


def _evs(boards, cps, bests):
    return [an.PosEval(c, bm, None) for c, bm in zip(cps, bests)]


def test_classification_and_accuracy():
    moves = [chess.Move.from_uci(u) for u in ["e2e4", "e7e5", "d1h5", "b8c6", "h5f7"]]
    boards = [chess.Board()]
    for m in moves:
        b = boards[-1].copy()
        b.push(m)
        boards.append(b)
    # white's 3.Qh5 is a clear drop vs the engine's best, black answers well, Qxf7?? hangs the queen
    cps = [30, 30, 25, -150, -160, -900]
    bests = ["e2e4", "e7e5", "g1f3", "g8f6", "g1f3", None]
    res = an.classify(boards, moves, _evs(boards, cps, bests))
    cls = [r["cls"] for r in res]
    assert cls[0] == "best" or cls[0] == "book"
    assert cls[2] in ("mistake", "blunder", "miss", "inaccuracy")
    assert cls[4] == "blunder"
    full = an.summarize(chess.STARTING_FEN, [m.uci() for m in moves], _evs(boards, cps, bests))
    assert full["white"]["accuracy"] < full["black"]["accuracy"]
    assert full["white"]["counts"]["blunder"] == 1
    assert 300 <= full["white"]["rating"] <= full["black"]["rating"]


def test_book_names():
    b = chess.Board()
    for u in "e2e4 c7c5 g1f3 d7d6".split():
        b.push_uci(u)
    assert an.book_name(chess.Board(b.fen())) is not None


def test_sprites_from_real_chesscom_screenshot():
    from alienbot.capture.board_detect import find_board

    im = cv2.cvtColor(cv2.imread("tests/fixtures/user_classic_start.png"), cv2.COLOR_BGR2RGB)
    r = find_board(im, down=3)
    sp = extract_sprites(im[r.y:r.y + r.size, r.x:r.x + r.size], chess.STARTING_BOARD_FEN, False)
    assert sp is not None and sorted(sp) == sorted(ALL_KEYS)
    # the same board seen from black's side gives the same pieces; a position that disagrees with the screen is refused
    assert extract_sprites(im[r.y:r.y + r.size, r.x:r.x + r.size], "8/8/8/8/8/8/8/K6k", False) is None
    flipped = cv2.rotate(im[r.y:r.y + r.size, r.x:r.x + r.size], cv2.ROTATE_180)
    assert sorted(extract_sprites(flipped, chess.STARTING_BOARD_FEN, True)) == sorted(ALL_KEYS)


def test_export_formats(tmp_path):
    from alienbot.history.export import export_games

    g = store.GameRecord(id="x", started=1.0, moves=GAME, my_color=True, result="*")
    for ext in ("pgn", "json", "csv"):
        out = tmp_path / f"g.{ext}"
        assert export_games([g], str(out)) == 1
        assert out.read_text(encoding="utf-8").strip()
    import chess.pgn

    pg = chess.pgn.read_game(open(tmp_path / "g.pgn", encoding="utf-8"))
    assert [m.uci() for m in pg.mainline_moves()] == GAME


def test_restart_mid_game_resumes_the_same_record():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, GAME[:7])
    r.flush(500.0)  # app closed
    assert len(saved) == 1
    first = saved[0]
    # app relaunched 20 s later and sees the game 3 plies further along: one game, not two
    r2 = Recorder(on_saved=saved.append, last_game=lambda: first)
    b = chess.Board()
    for u in GAME:
        b.push_uci(u)
    r2.feed(st(b), 520.0)
    assert r2.rec is first and len(first.moves) == len(GAME)
    r2.flush(900.0)
    assert saved[-1] is first and len(saved) == 2 and len({g.id for g in saved}) == 1
    assert len(store.load_all()) == 1


def test_other_game_is_not_merged():
    saved = []
    r = Recorder(on_saved=saved.append)
    play(r, GAME[:7])
    r.flush(500.0)
    r2 = Recorder(on_saved=saved.append, last_game=lambda: saved[0])
    r2.feed(st(chess.Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1")), 520.0)
    assert r2.rec is not saved[0]


def test_long_jump_is_explained():
    b = chess.Board()
    t = chess.Board()
    for u in GAME[:6]:
        t.push_uci(u)
    path = explain(b, t.fen(), 8)
    assert path is not None and len(path) == 6
