"""Idle Windows shortcut listener. Load Qt only on the first shortcut."""
import ctypes
from ctypes.wintypes import MSG
import sys

import win32event

from app.launch import instance, wake


def main():
    quit_event = win32event.CreateEvent(None, True, False, "Local\\Voxis-quit-launcher")
    if "--quit" in sys.argv:
        win32event.SetEvent(quit_event)
        return
    guard = instance("launcher")
    if guard is None:
        return
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = ctypes.c_void_p
    registered = False
    qt = None
    msg = MSG()
    try:
        while True:
            if not registered:
                registered = bool(api.RegisterHotKey(None, 1, 0x4002, 0x20))
                if registered:
                    shortcut = instance("shortcut")
            result = win32event.MsgWaitForMultipleObjects(
                (quit_event,), False, win32event.INFINITE if registered else 1500,
                win32event.QS_ALLINPUT)
            if result == win32event.WAIT_OBJECT_0:
                break
            while api.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                if msg.message == 0x0312 and msg.wParam == 1:
                    window = api.GetForegroundWindow()
                    if qt is None:
                        from PySide6.QtCore import QCoreApplication
                        qt = QCoreApplication([])
                    wake("push", str(window))
                else:
                    api.TranslateMessage(ctypes.byref(msg))
                    api.DispatchMessageW(ctypes.byref(msg))
    finally:
        if registered:
            api.UnregisterHotKey(None, 1)


if __name__ == "__main__":
    main()
