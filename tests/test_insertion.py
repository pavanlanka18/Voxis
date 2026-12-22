from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app import insertion


def test_windows_terminal_focus(monkeypatch):
    import win32gui
    import win32process

    field = SimpleNamespace(CurrentControlType=50020, CurrentClassName="TermControl",
                            CurrentIsEnabled=True, CurrentIsPassword=False,
                            CurrentHasKeyboardFocus=True, CurrentProcessId=123,
                            GetRuntimeId=lambda: (42, 1, 4, 3))
    monkeypatch.setattr(insertion, "automation", lambda: SimpleNamespace(GetFocusedElement=lambda: field))
    monkeypatch.setattr(win32gui, "GetForegroundWindow", lambda: 1)
    monkeypatch.setattr(win32process, "GetWindowThreadProcessId", lambda hwnd: (1, 123))
    monkeypatch.setattr(win32gui, "GetClassName", lambda hwnd: "CASCADIA_HOSTING_WINDOW_CLASS")
    assert insertion.focused_target() == (1, 123, 123, (42, 1, 4, 3))
    field.CurrentIsPassword = True
    assert insertion.focused_target() is None
    field.CurrentIsPassword = False
    field.CurrentClassName = "TextBlock"
    assert insertion.focused_target() is None
    field.CurrentClassName = "TermControl"
    monkeypatch.setattr(win32gui, "GetClassName", lambda hwnd: "OtherWindow")
    assert insertion.focused_target() is None


@pytest.fixture
def api(monkeypatch):
    keyboard = Mock()
    keyboard.GetAsyncKeyState.return_value = 0
    keyboard.SendInput.side_effect = lambda count, events, size: count
    monkeypatch.setattr(insertion.ct, "windll", SimpleNamespace(user32=keyboard), raising=False)
    monkeypatch.setattr(insertion, "focused_target", lambda: "original")
    return keyboard


def test_unicode_only(api):
    text = "Hello 🙂"
    assert insertion.insert_text("original", text)
    count, events, size = api.SendInput.call_args.args
    assert size in (28, 40)
    assert count == len(text.encode("utf-16-le"))
    for i, event in enumerate(events):
        assert event.kind == 1
        assert event.payload.key.vk == 0
        assert event.payload.key.flags == (6 if i % 2 else 4)
        assert event.payload.key.scan == events[i - i % 2].payload.key.scan


@pytest.mark.parametrize("text", ["", "a\nb", "a\r", "a\tb", "\x1b"])
def test_no_controls(api, text):
    assert not insertion.insert_text("original", text)
    api.SendInput.assert_not_called()


def test_recheck_window_and_modifiers(api):
    assert not insertion.insert_text("different", "draft")
    api.GetAsyncKeyState.return_value = 0x8000
    assert not insertion.insert_text("original", "draft")
    api.SendInput.assert_not_called()


def test_rejected_input(api):
    api.SendInput.side_effect = None
    api.SendInput.return_value = 0
    assert not insertion.insert_text("original", "draft")


@pytest.mark.parametrize("ctrl", [0xA2, 0xA3])
def test_live_ctrl_space_batch(api, ctrl):
    api.GetAsyncKeyState.side_effect = lambda key: 0x8000 if key in (17, 32, ctrl) else 0
    assert not insertion.insert_text("original", "a")
    assert insertion.insert_text("original", "a", push_held=True)
    _, events, _ = api.SendInput.call_args.args
    assert [e.payload.key.vk for e in events] == [ctrl, 0, 0, ctrl]
    assert [e.payload.key.flags & 2 for e in events] == [2, 0, 2, 0]
