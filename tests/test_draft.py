import os
from unittest.mock import Mock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app import draft


@pytest.fixture
def dialog(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(draft, "model_ready", lambda: True)
    window = draft.Draft(Mock(), Mock())
    window.recorder = Mock()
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
