import os
from unittest.mock import Mock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app import draft
from app.bridge import tray_action


def test_hold_ctrl_space(monkeypatch):
    api = Mock()
    monkeypatch.setattr(draft.ctypes, "windll", Mock(user32=api), raising=False)
    api.GetAsyncKeyState.side_effect = [0x8000, 0x8000, 0x8000, 1, 0]
    assert draft.chord_down()
    assert not draft.chord_down()
    assert not draft.chord_down()
    assert [call.args[0] for call in api.GetAsyncKeyState.call_args_list] == [17, 32, 17, 32, 17]


@pytest.fixture
def dialog(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(draft, "model_ready", lambda: True)
    window = draft.Draft(Mock(), Mock())
    window.recorder = Mock()
    window.recorder.frames = []
    window.recorder.samples = 0
    window.recorder.level = 0.0
    window.recorder.release.return_value = window.recorder.frames
    window.recorder.failed.is_set.return_value = False
    window.recorder.stream.active = True
    window.transcribe = Mock(return_value="Create a blue folder.")
    yield window
    window.shutdown()
    app.processEvents()


def test_missing_model(dialog, monkeypatch):
    monkeypatch.setattr(draft, "model_ready", lambda: False)
    dialog.start()
    dialog.recorder.start.assert_not_called()
    dialog.stop_audio.assert_not_called()
    dialog.notify.assert_called_once()


@pytest.mark.parametrize("change", [False, True])
def test_live_before_stop_and_pending_tail(dialog, monkeypatch, change):
    focus = Mock(return_value="codex")
    send = Mock(return_value=True)
    monkeypatch.setattr(draft, "focused_target", focus)
    monkeypatch.setattr(draft, "insert_text", send)
    dialog.transcribe.side_effect = ["First", " second", " third"]
    dialog.start(direct=True)
    for i in (1, 2):
        dialog.recorder.frames.append(i)
        dialog.recorder.samples += 16000
        dialog.tick()
        dialog.job.result(timeout=2)
        if i == 1:
            dialog.tick()
            assert dialog.mode == "recording"
            send.assert_called_once_with("codex", "First")
    if change:
        focus.return_value = "other"
    dialog.recorder.frames.append(3)
    tray_action("stop", "", Mock(), dialog, lambda: True)
    dialog.tick()
    dialog.job.result(timeout=2)
    dialog.tick()
    assert [c.args[0] for c in dialog.transcribe.call_args_list] == [[1], [2], [3]]
    if change:
        send.assert_called_once()
        assert dialog.editor.toPlainText() == " second third"
    else:
        assert dialog.mode == "idle"
        assert "".join(c.args[1] for c in send.call_args_list) == "First second third"


@pytest.mark.parametrize("case", ["direct", "switched", "preview", "cancel"])
def test_agent_listen_finish(dialog, monkeypatch, case):
    focus = Mock(return_value="codex")
    send = Mock(return_value=True)
    monkeypatch.setattr(draft, "focused_target", focus)
    monkeypatch.setattr(draft, "insert_text", send)
    monkeypatch.setattr(draft, "chord_down", lambda: False)
    assert tray_action("listen", "", Mock(), dialog, lambda: True,
                       direct=case != "preview") == "Recording"
    dialog.tick()
    assert dialog.mode == "recording"
    if case == "cancel":
        dialog.cancel.click()
        send.assert_not_called()
        dialog.transcribe.assert_not_called()
        return
    dialog.primary.click()
    dialog.job.result(timeout=2)
    if case == "switched":
        focus.return_value = "other"
    dialog.tick()
    if case == "direct":
        send.assert_called_once_with("codex", "Create a blue folder.")
        assert dialog.mode == "idle" and not dialog.isVisible()
    else:
        send.assert_not_called()
        assert dialog.mode == "preview"
        assert dialog.editor.toPlainText() == "Create a blue folder."


def test_denied_microphone(dialog):
    dialog.recorder.start.side_effect = PermissionError()
    dialog.start()
    assert dialog.mode == "idle"
    dialog.recorder.release.assert_called_once()
    dialog.notify.assert_called_once()


def test_cancel_recording(dialog):
    dialog.start()
    assert dialog.mode == "recording"
    dialog.cancel.click()
    dialog.recorder.release.assert_called_once()
    dialog.transcribe.assert_not_called()
    assert not dialog.timer.isActive()


def test_hold_release_preview_and_discard(dialog, monkeypatch):
    monkeypatch.setattr(draft, "chord_down", lambda: True)
    dialog.start(held=True)
    assert dialog.mode == "recording"
    monkeypatch.setattr(draft, "chord_down", lambda: False)
    dialog.tick()
    dialog.recorder.release.assert_called_once()
    dialog.job.result(timeout=2)
    dialog.tick()
    assert dialog.editor.toPlainText() == "Create a blue folder."
    dialog.editor.setPlainText("Edited draft")
    dialog.start()
    assert dialog.editor.toPlainText() == "Edited draft"
    dialog.cancel.click()
    assert not dialog.editor.toPlainText()
    assert dialog.mode == "idle"


def test_cancel_pending_result(dialog):
    dialog.start()
    dialog.advance()
    dialog.reject()
    dialog.tick()
    assert dialog.cancelled.is_set()
    assert not dialog.isVisible()
    assert dialog.job is None


def test_empty_result(dialog):
    dialog.transcribe.return_value = ""
    dialog.start()
    dialog.advance()
    dialog.job.result(timeout=2)
    dialog.tick()
    assert dialog.mode == "idle"
    dialog.notify.assert_called_once()


@pytest.mark.parametrize("change", ["none", "switch", "unknown", "rejected"])
def test_direct_or_fallback(dialog, monkeypatch, change):
    focus = Mock(return_value=None if change == "unknown" else "terminal")
    send = Mock(return_value=change != "rejected")
    monkeypatch.setattr(draft, "focused_target", focus)
    monkeypatch.setattr(draft, "insert_text", send)
    monkeypatch.setattr(draft, "chord_down", lambda: True)
    dialog.start(held=True, direct=True)
    if change == "switch":
        focus.return_value = "other"
        dialog.tick()
        focus.return_value = "terminal"
    monkeypatch.setattr(draft, "chord_down", lambda: False)
    dialog.tick()
    dialog.job.result(timeout=2)
    dialog.tick()
    if change in ("switch", "unknown"):
        send.assert_not_called()
    else:
        send.assert_called_once_with("terminal", "Create a blue folder.")
    if change == "none":
        assert dialog.mode == "idle"
        assert not dialog.isVisible()
    else:
        assert dialog.mode == "preview"
        assert dialog.editor.toPlainText() == "Create a blue folder."
