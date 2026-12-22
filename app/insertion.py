"""Explicit push-to-talk insertion on Windows. Never use the clipboard or press Enter."""
import ctypes as ct
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def automation():
    import comtypes.client

    uia = comtypes.client.GetModule("UIAutomationCore.dll")
    return comtypes.client.CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)


def focused_target():
    """Identify the window and the specific focused control, without reading its text."""
    try:
        import win32gui
        import win32process

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid == os.getpid():
            return None
        field = automation().GetFocusedElement()
        if not field.CurrentIsEnabled or field.CurrentIsPassword or not field.CurrentHasKeyboardFocus:
            return None
        kind = field.CurrentControlType
        host = win32gui.GetClassName(hwnd)
        terminal = host in ("CASCADIA_HOSTING_WINDOW_CLASS", "ConsoleWindowClass")
        # Windows Terminal exposes its pane as UIA Text, like ordinary static labels.
        terminal_pane = (host == "CASCADIA_HOSTING_WINDOW_CLASS" and kind == 50020
                         and field.CurrentClassName == "TermControl")
        if kind not in (50004, 50030) and not terminal_pane:
            return None
        if not terminal:
            # UIA_ValueIsReadOnlyPropertyId. Reject unknown document surfaces.
            readonly = field.GetCurrentPropertyValueEx(30046, True)
            if readonly is not False:
                return None
        identity = tuple(field.GetRuntimeId())
        if identity and hwnd == win32gui.GetForegroundWindow():
            return hwnd, pid, field.CurrentProcessId, identity
    except Exception:
        # A closing window or an inaccessible UIA provider cannot be targeted safely.
        return None
    return None


class Keyboard(ct.Structure):
    _fields_ = [("vk", ct.c_uint16), ("scan", ct.c_uint16), ("flags", ct.c_uint32),
                ("time", ct.c_uint32), ("extra", ct.c_size_t)]


class Payload(ct.Union):
    # INPUT includes the larger MOUSEINPUT member even for keyboard events.
    _fields_ = [("key", Keyboard), ("padding", ct.c_byte * (32 if ct.sizeof(ct.c_void_p) == 8 else 24))]


class Input(ct.Structure):
    _fields_ = [("kind", ct.c_uint32), ("payload", Payload)]


def insert_text(target, text):
    if not target or not text or not text.isprintable():
        return False
    units = memoryview(text.encode("utf-16-le")).cast("H")
    inputs = (Input * (len(units) * 2))()
    for i, unit in enumerate(units):
        for offset, flags in enumerate((4, 6)):  # KEYEVENTF_UNICODE, then KEYUP
            item = inputs[2 * i + offset]
            item.kind = 1
            item.payload.key = Keyboard(0, unit, flags, 0, 0)
    api = ct.windll.user32
    if focused_target() != target:
        return False
    if any(api.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18, 91, 92)):
        return False
    return api.SendInput(len(inputs), inputs, ct.sizeof(Input)) == len(inputs)
