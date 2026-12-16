from __future__ import annotations

import argparse
import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon


def main() -> int:
    parser = argparse.ArgumentParser(description="JARVIS Windows study and productivity co-pilot")
    parser.add_argument("--api", action="store_true", help="Run only the local FastAPI backend")
    parser.add_argument("--startup", action="store_true", help="Start in the notification area with global hotkeys active")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.api:
        import uvicorn

        from jarvis.api import app

        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            reload=False,
            log_config={"version": 1, "disable_existing_loggers": False},
        )
        return 0

    if hasattr(ctypes, "windll"):
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("JARVIS.Desktop.1")
        except (AttributeError, OSError):
            pass
    app = QApplication(sys.argv[:1])
    app.setApplicationName("JARVIS")
    app.setOrganizationName("JARVIS")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    from jarvis.config import config
    from jarvis.ui import JarvisWindow

    window = JarvisWindow()
    icon = QIcon(str(Path(__file__).resolve().parent / "jarvis" / "assets" / "icon.png"))
    window.setWindowIcon(icon)
    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip(f"JARVIS — {config.settings.hotkey_toggle} to show or hide")
    menu = QMenu()
    menu.addAction("Show / hide JARVIS", window.toggle_hud)
    menu.addAction("Emergency stop", window.emergency_stop)
    menu.addSeparator()
    menu.addAction("Quit JARVIS", window.close)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: window.toggle_hud()
        if reason == QSystemTrayIcon.ActivationReason.Trigger
        else None
    )
    tray.show()
    app.aboutToQuit.connect(tray.hide)
    if not args.startup:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
