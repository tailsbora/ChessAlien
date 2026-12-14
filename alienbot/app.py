import os
import sys

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
# keep numeric libraries single-threaded: the app must never compete with the browser for CPU
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

FONT = "Lexend"


def load_fonts() -> str:
    """Register the bundled Lexend font; returns the family to use."""
    from PySide6.QtGui import QFontDatabase

    path = os.path.join(os.path.dirname(__file__), "assets", "fonts", "Lexend.ttf")
    if os.path.exists(path) and QFontDatabase.addApplicationFont(path) >= 0:
        return FONT
    return "Segoe UI" if sys.platform == "win32" else ("Helvetica Neue" if sys.platform == "darwin" else "Noto Sans")


def lower_priority():
    """Run below normal priority so the browser / game always wins the CPU."""
    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
        else:
            os.nice(5)
    except Exception:
        pass


def set_app_identity():
    """Windows groups taskbar buttons by the process: without our own id the taskbar shows the Python icon."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("tailsbora.ChessAlien")
        except Exception:
            pass


def _install_crash_log():
    """An unexpected exception in the GUI must leave a trace (pythonw has no console) and must not take the app down."""
    import time
    import traceback

    def hook(et, ev, tb):
        try:
            from .config import APP_DIR

            os.makedirs(APP_DIR, exist_ok=True)
            with open(os.path.join(APP_DIR, "crash.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(traceback.format_exception(et, ev, tb)) + "\n")
        except Exception:
            pass

    sys.excepthook = hook


def main() -> int:
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    set_app_identity()
    app = QApplication(sys.argv)
    app.setApplicationName("Chess Alien")
    app.setDesktopFileName("chess-alien")  # Linux: lets the desktop match the window to its launcher / icon
    from .ui import icons as _icons

    app.setWindowIcon(_icons.logo_icon("#9bf5b6", "#1d7a3e"))
    # one instance only: a second copy would see the first one's mini board and fight over the CPU
    import hashlib

    from PySide6.QtCore import QSharedMemory

    from .config import APP_DIR

    app._single = QSharedMemory("AlienBot-" + hashlib.md5(APP_DIR.encode()).hexdigest()[:10])
    if not app._single.create(1):
        # a crashed instance leaves its shared-memory segment behind on Linux/macOS: attach + detach frees a stale one
        app._single.attach()
        app._single.detach()
        if not app._single.create(1):
            return 0
    lower_priority()
    _install_crash_log()
    app.setFont(QFont(load_fonts(), 10, QFont.Normal))
    app.setQuitOnLastWindowClosed(False)
    from .ui.capture_guard import Guard
    from .ui.main_window import MainWindow
    from .ui.overlay import Overlay

    guard = Guard(keep=(Overlay,))
    app.installEventFilter(guard)
    app._guard = guard
    win = MainWindow(app)
    win.show()
    return app.exec()
