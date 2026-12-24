from __future__ import annotations

import argparse
import ctypes
import hashlib
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon


def apply_dark_palette(app: QApplication) -> None:
    palette = QPalette()
    colours = {
        QPalette.ColorRole.Window: "#071823",
        QPalette.ColorRole.WindowText: "#d9f3f7",
        QPalette.ColorRole.Base: "#03121b",
        QPalette.ColorRole.AlternateBase: "#0a2632",
        QPalette.ColorRole.ToolTipBase: "#08232e",
        QPalette.ColorRole.ToolTipText: "#e7fcff",
        QPalette.ColorRole.Text: "#d9f3f7",
        QPalette.ColorRole.Button: "#092632",
        QPalette.ColorRole.ButtonText: "#d9f3f7",
        QPalette.ColorRole.BrightText: "#ffffff",
        QPalette.ColorRole.Link: "#55d6e7",
        QPalette.ColorRole.Highlight: "#14677a",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: "#78939c",
        QPalette.ColorRole.Light: "#1a6474",
        QPalette.ColorRole.Midlight: "#124552",
        QPalette.ColorRole.Mid: "#0d303c",
        QPalette.ColorRole.Dark: "#020d16",
        QPalette.ColorRole.Shadow: "#01070c",
    }
    for role, colour in colours.items():
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)


def main() -> int:
    parser = argparse.ArgumentParser(description="JARVIS Windows study and productivity co-pilot")
    parser.add_argument("--api", action="store_true", help="Run only the local FastAPI backend")
    parser.add_argument("--startup", action="store_true", help="Start in the notification area with global hotkeys active")
    parser.add_argument("--hud", action="store_true", help="Open the transparent HUD instead of Control Centre")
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
    apply_dark_palette(app)
    app.setQuitOnLastWindowClosed(False)
    from jarvis.config import DATA_DIR, config
    from jarvis.control_center import ControlCenter
    from jarvis.ui import JarvisWindow

    instance_name = "JARVIS.Desktop." + hashlib.sha256(str(DATA_DIR).encode("utf-8")).hexdigest()[:20]
    probe = QLocalSocket()
    probe.connectToServer(instance_name)
    if probe.waitForConnected(750):
        if not args.startup:
            probe.write(b"show")
            probe.flush()
            probe.waitForBytesWritten(750)
        probe.disconnectFromServer()
        return 0
    QLocalServer.removeServer(instance_name)
    instance_server = QLocalServer(app)
    instance_server.listen(instance_name)

    window = JarvisWindow()
    control_center = ControlCenter(window)

    def show_existing() -> None:
        while instance_server.hasPendingConnections():
            socket = instance_server.nextPendingConnection()
            socket.readAll()
            socket.disconnectFromServer()
        control_center.show()
        control_center.raise_()
        control_center.activateWindow()

    instance_server.newConnection.connect(show_existing)
    app.aboutToQuit.connect(instance_server.close)
    icon = QIcon(str(Path(__file__).resolve().parent / "jarvis" / "assets" / "icon.png"))
    window.setWindowIcon(icon)
    control_center.setWindowIcon(icon)
    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip(
        "JARVIS — global shortcuts unavailable; open Settings"
        if window.hotkey_error
        else f"JARVIS — {config.settings.hotkey_toggle} to show or hide"
    )
    menu = QMenu()
    menu.addAction("Open Control Centre", control_center.show)
    menu.addAction("Show / hide HUD", window.toggle_hud)
    menu.addAction("Emergency stop", window.emergency_stop)
    menu.addSeparator()
    menu.addAction("Quit JARVIS", window.close)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: control_center.show()
        if reason == QSystemTrayIcon.ActivationReason.Trigger
        else None
    )
    tray.show()
    app.aboutToQuit.connect(tray.hide)
    if window.hotkey_error:
        tray.showMessage(
            "JARVIS started without global shortcuts",
            "The app is still available. Open Settings and choose different shortcuts if another app is using them.",
            QSystemTrayIcon.MessageIcon.Warning,
            10000,
        )
    if not args.startup:
        if args.hud:
            window.show()
        else:
            control_center.show()
            control_center.raise_()
            control_center.activateWindow()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
