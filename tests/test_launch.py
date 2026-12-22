from unittest.mock import Mock, call

import win32gui
import codex_control

from app import bridge, draft, launch


def test_exit_waits_for_tray_and_never_wakes_it(monkeypatch):
    send = Mock(side_effect=["Exiting", "Voxis unavailable. Start the tray app."])
    monkeypatch.setattr(codex_control, "request", send)
    monkeypatch.setattr(codex_control, "instance", Mock(side_effect=[None, object(), object()]))
    monkeypatch.setattr(codex_control, "wake", Mock(side_effect=AssertionError))
    assert codex_control.exit_tray() == "Voxis tray closed."
    assert codex_control.exit_tray() == "Voxis is already closed."
    assert send.call_args_list == [call("exit"), call("exit")]


def test_wake_polls_only_ping_then_delivers_once(monkeypatch):
    spawn = Mock()
    unavailable = "Voxis unavailable. Start the tray app."
    send = Mock(side_effect=[unavailable, unavailable, "Ready", "No response from Voxis."])
    monkeypatch.setattr(launch, "spawn_tray", spawn)
    monkeypatch.setattr(bridge, "request", send)
    assert launch.wake("listen") == "No response from Voxis."
    spawn.assert_called_once()
    assert send.call_args_list == [call("ping")] * 3 + [call("listen", "")]


def test_open_existing_and_stop_do_not_spawn(monkeypatch):
    spawn = Mock()
    monkeypatch.setattr(launch, "spawn_tray", spawn)
    send = Mock(return_value="Ready")
    monkeypatch.setattr(bridge, "request", send)
    assert launch.wake() == "Ready"
    launch.wake("stop")
    assert send.call_args_list == [call("ping"), call("stop", "")]
    spawn.assert_not_called()


def test_delayed_shortcut_requires_held_keys_and_same_window(monkeypatch):
    dialog = Mock(mode="recording")
    monkeypatch.setattr(win32gui, "GetForegroundWindow", lambda: 42)
    monkeypatch.setattr(draft, "chord_down", lambda: False)
    bridge.tray_action("push", "42", None, dialog, lambda: False, direct=True)
    monkeypatch.setattr(draft, "chord_down", lambda: True)
    bridge.tray_action("push", "43", None, dialog, lambda: False, direct=True)
    dialog.start.assert_not_called()
    bridge.tray_action("push", "42", None, dialog, lambda: False, direct=True)
    dialog.start.assert_called_once_with(held=True, direct=True)
