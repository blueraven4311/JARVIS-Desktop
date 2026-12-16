from __future__ import annotations

import ctypes
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget


GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000


def set_windows_click_through(window: QWidget, enabled: bool) -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    hwnd = int(window.winId())
    user32.GetWindowLongPtrW.restype = ctypes.c_longlong
    user32.SetWindowLongPtrW.restype = ctypes.c_longlong
    window.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, enabled)
    ctypes.set_last_error(0)
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    if enabled:
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
    else:
        style &= ~WS_EX_TRANSPARENT
        style &= ~WS_EX_NOACTIVATE
        style |= WS_EX_LAYERED
    if user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style) == 0 and ctypes.get_last_error():
        raise RuntimeError(f"Windows could not update click-through styling (error {ctypes.get_last_error()}).")
