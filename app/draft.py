import ctypes
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from app.dictation import LIMIT, Recorder, Transcriber, model_ready


def chord_down():
    return all(ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000
               for key in (0x11, 0x12, ord("M")))


class Draft(QDialog):
    def __init__(self, stop_audio, notify):
        super().__init__()
        self.setWindowTitle("Voxis · Dictation")
        self.setWindowFlag(Qt.WindowStaysOnTopHint)
        self.setMinimumWidth(380)
        self.stop_audio = stop_audio
        self.notify = notify
        self.recorder = Recorder()
        self.transcribe = Transcriber()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.mode = "idle"
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setStyleSheet("font: 600 15px 'Segoe UI'; padding: 6px;")
        layout.addWidget(self.status)
        self.editor = QPlainTextEdit()
        layout.addWidget(self.editor)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        self.cancel = QPushButton("Cancel")
        self.primary = QPushButton("Finish")
        buttons.addStretch()
        for button in (self.cancel, self.primary):
            button.setAutoDefault(False)
            buttons.addWidget(button)
        self.cancel.clicked.connect(self.reject)
        self.primary.clicked.connect(self.advance)
        self.editor.textChanged.connect(self.edited)

    def edited(self):
        if self.mode == "preview":
            self.primary.setText("Copy")
            self.primary.setEnabled(bool(self.editor.toPlainText().strip()))

    def start(self, held=False):
        if self.mode != "idle":
            self.showNormal()
            self.raise_()
            return
        if held and not chord_down():
            return
        if not model_ready():
            self.notify("Model missing. Run python -m app.dictation in the Voxis environment.")
            return
        self.stop_audio()
        self.held = held
        self.mode = "recording"
        self.editor.hide()
        self.cancel.setText("Cancel")
        self.primary.setText("Finish")
        self.primary.setEnabled(True)
        self.status.setText("● Opening microphone…")
        self.adjustSize()
        self.showNormal()
        try:
            self.recorder.start()
        except Exception:
            self.fail("Cannot record. Check the default microphone, Windows permissions and setup.")
            return
        self.started = monotonic()
        self.timer.start(50)
        self.tick()

    def tick(self):
        if self.mode == "recording":
            elapsed = int(monotonic() - self.started)
            if self.recorder.failed.is_set() or not self.recorder.stream.active:
                self.fail("Microphone interrupted. Check your device and try again.")
            elif elapsed >= LIMIT or (self.held and not chord_down()):
                self.advance()
            else:
                self.status.setText(f"● Recording   {elapsed // 60}:{elapsed % 60:02d} / 2:00")
        elif self.mode == "working" and self.job.done():
            self.timer.stop()
            try:
                text = self.job.result()
            except Exception:
                self.fail("Transcription failed. Check the local model and dependencies.")
                return
            self.job = None
            if not text:
                self.fail("No speech detected. Try again.")
                return
            self.mode = "preview"
            self.status.setText("Review your draft")
            self.cancel.setText("Discard")
            self.editor.setPlainText(text)
            self.editor.show()
            self.resize(460, 260)
            self.editor.setFocus()

    def advance(self):
        if self.mode == "recording":
            frames = self.recorder.release()
            self.mode = "working"
            self.primary.setEnabled(False)
            self.status.setText("Transcribing locally…")
            self.cancelled = Event()
            self.job = self.pool.submit(self.transcribe, frames, self.cancelled)
        elif self.mode == "preview":
            QApplication.clipboard().setText(self.editor.toPlainText())
            self.primary.setText("Copied")

    def fail(self, message):
        self.reject()
        self.notify(message)

    def reject(self):
        self.timer.stop()
        self.recorder.release()
        if self.job is not None:
            self.cancelled.set()
            self.job.cancel()
            self.job = None
        self.mode = "idle"
        self.editor.clear()
        super().reject()

    def shutdown(self):
        self.reject()
        self.pool.shutdown(wait=False, cancel_futures=True)
