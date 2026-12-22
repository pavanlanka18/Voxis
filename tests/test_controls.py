import ctypes
import os
from ctypes.wintypes import MSG
from unittest.mock import Mock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app.controls import Hotkeys, PlaybackBar


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_bar_lifecycle(app):
    pause, replay = Mock(), Mock()
    stop = Mock()
    bar = PlaybackBar(pause, stop, replay)
    bar.set_status("Speaking")
    assert bar.isVisible()
    bar.pause.click()
    pause.assert_called_once()
    bar.set_status("Paused")
    assert bar.pause.accessibleName() == "Resume"
    bar.fold.click()
    assert bar.replay.isHidden() and bar.pause.isVisible()
    bar.stop.click()
    stop.assert_called_once()
    bar.fold.click()
    bar.replay.click()
    replay.assert_called_once()
    bar.dismiss.click()
    bar.set_status("Speaking")
    assert bar.isHidden()
    bar.show()
    assert bar.isVisible()
    bar.stop.click()
    assert stop.call_count == 2
    bar.set_status("Stopped")
    assert bar.isHidden()
    bar.deleteLater()


def test_shortcut_conflict_dispatch_and_cleanup(app, monkeypatch):
    api = Mock()
    api.RegisterHotKey.side_effect = [True, False, False]
    monkeypatch.setattr(ctypes, "windll", Mock(user32=api), raising=False)
    stop = Mock()
    keys = Hotkeys({"S": stop, "V": Mock(), "Ctrl+Space": Mock()})
    try:
        assert keys.failed == ["Ctrl+Alt+V", "Ctrl+Space"]
        api.RegisterHotKey.assert_any_call(None, 0x5602, 0x4002, 0x20)
        msg = MSG(message=0x0312, wParam=0x5600)
        keys.nativeEventFilter(b"windows_dispatcher_MSG", ctypes.addressof(msg))
        app.processEvents()
        stop.assert_called_once()
    finally:
        keys.close()
    api.UnregisterHotKey.assert_called_once_with(None, 0x5600)
