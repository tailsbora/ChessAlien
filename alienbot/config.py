"""Persistent settings (JSON in %APPDATA%/AlienBot)."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field

def _root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _python_for_launch() -> str:
    """The interpreter to start at login: the project's venv if there is one (windowless pythonw on Windows)."""
    root = _root()
    if sys.platform == "win32":
        cand = [os.path.join(root, ".venv", "Scripts", "pythonw.exe")]
    else:
        cand = [os.path.join(root, ".venv", "bin", "python")]
    for c in cand:
        if os.path.exists(c):
            return c
    return sys.executable


def startup_link() -> str:
    """Where the 'launch at login' entry lives on this OS."""
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "Chess Alien.lnk")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents", "com.tailsbora.chessalien.plist")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "autostart", "chess-alien.desktop")


def startup_enabled() -> bool:
    return os.path.exists(startup_link())


def set_launch_at_startup(enabled: bool) -> bool:
    """Create / remove the login entry: Startup-folder shortcut (Windows), LaunchAgent (macOS), autostart .desktop (Linux)."""
    link = startup_link()
    try:
        if not enabled:
            if os.path.exists(link):
                os.remove(link)
            return True
        root, py = _root(), _python_for_launch()
        os.makedirs(os.path.dirname(link), exist_ok=True)
        icon = os.path.join(root, "assets", "alienbot.ico" if sys.platform == "win32" else "alienbot.png")
        if sys.platform == "win32":
            import win32com.client  # type: ignore

            sh = win32com.client.Dispatch("WScript.Shell").CreateShortCut(link)
            sh.TargetPath = py
            sh.Arguments = "-m alienbot"
            sh.WorkingDirectory = root
            if os.path.exists(icon):
                sh.IconLocation = icon
            sh.Save()
        elif sys.platform == "darwin":
            with open(link, "w", encoding="utf-8") as f:
                f.write(
                    '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>\n'
                    "<key>Label</key><string>com.tailsbora.chessalien</string>\n"
                    f"<key>ProgramArguments</key><array><string>{py}</string><string>-m</string><string>alienbot</string></array>\n"
                    f"<key>WorkingDirectory</key><string>{root}</string>\n"
                    "<key>RunAtLoad</key><true/>\n</dict></plist>\n"
                )
        else:
            with open(link, "w", encoding="utf-8") as f:
                f.write(
                    "[Desktop Entry]\nType=Application\nName=Chess Alien\nComment=Chess assistant\n"
                    f'Exec="{py}" -m alienbot\nPath={root}\nIcon={icon}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n'
                )
        return True
    except Exception:
        return False


def _default_app_dir() -> str:
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA", home), "AlienBot")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "AlienBot")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "AlienBot")


APP_DIR = os.environ.get("ALIENBOT_HOME") or _default_app_dir()
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")
TEMPLATES_PATH = os.path.join(APP_DIR, "templates.npz")


@dataclass
class Settings:
    elo: int = 3500
    scheme: str = "alien"
    # overlay colours (hex) + opacity
    from_color: str = "#ff8c00"  # orange: the piece to move (path is orange too, destination blue)
    path_color: str = "#ff8c00"
    dest_color: str = "#3d9bff"
    overlay_alpha: float = 0.5
    show_path: bool = True
    show_percent: bool = True
    # capture
    monitor: int = 1
    region: list = field(default_factory=list)  # [x, y, size] in physical pixels, empty = auto-detect
    interval_ms: int = 70
    last_region: list = field(default_factory=list)  # last auto-detected board, tried first at launch
    region_locked: bool = False  # True only after a manual drag-selection
    # behaviour
    engine: str = "stockfish"  # "stockfish" | "neural"
    think_ms: int = 150
    ask_opponent: bool = False  # always play at full strength; the Elo selector stays available
    schema: int = 4
    hide_from_capture: bool = True  # exclude our windows (incl. the move overlay) from screenshots / screen sharing
    delay_min_s: int = 0  # random wait before a suggestion is shown: somewhere in [min, max] seconds
    delay_max_s: int = 0
    user_color: str = "auto"  # "auto" = whatever the app recognises (board orientation); "white" / "black" = manual override
    autoplay: bool = False  # physically click the suggested move (start square, then end square)
    autoplay_warned: bool = False  # the one-time fair-play warning was shown
    autoplay_overlay: bool = False  # keep showing the move colours while auto-play is on
    autoplay_speed: float = 1.5  # pointer speed multiplier
    opening: str = "auto"  # "auto" = engine decides, else a name from engine/openings.py
    humanize: float = 1.0  # multiplier on the extra randomness for sub-trained elos
    minimize_to_corner: bool = True
    start_collapsed: bool = False
    window_pos: list = field(default_factory=list)

    @classmethod
    def load(cls) -> "Settings":
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            if known.get("interval_ms") in (300, 120):  # old defaults -> faster
                known["interval_ms"] = 70
            if int(known.get("schema", 1)) < 2:  # v2: no opponent prompt, full strength by default
                known["elo"], known["ask_opponent"], known["schema"] = 2500, False, 2
            if int(known.get("schema", 1)) < 3:  # v3: from + path orange, destination blue
                known["from_color"], known["path_color"], known["dest_color"], known["schema"] = "#ff8c00", "#ff8c00", "#3d9bff", 3
            if int(known.get("schema", 1)) < 4:  # v4: default rating 3500 (only moves users still on the old default)
                if known.get("elo") == 2500:
                    known["elo"] = 3500
                known["schema"] = 4
            if known.get("think_ms") in (180, 400, 450, 500):  # snappier default: ~0.25 s per suggestion
                known["think_ms"] = 150
            known["engine"] = "stockfish"  # the human-like net is no longer selectable
            return cls(**known)
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self):
        os.makedirs(APP_DIR, exist_ok=True)
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)
        os.replace(tmp, SETTINGS_PATH)
