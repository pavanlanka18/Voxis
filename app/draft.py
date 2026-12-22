import ctypes
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from app.controls import PUSH_VK
from app.dictation import LIMIT, RATE, Recorder, Transcriber, model_ready
from app.streaming import LiveDecoder
from app.insertion import focused_target, insert_text


def chord_down():
    return all(ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000
               for key in (0x11, PUSH_VK))  # VK_CONTROL and VK_SPACE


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
        self.target = None
        self.mode = "idle"
        self.live = None
        self.language = None
        self.escape = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setStyleSheet("font: 600 15px 'Segoe UI'; padding: 6px;")
        layout.addWidget(self.status)
        self.editor = QPlainTextEdit()
        layout.addWidget(self.editor)
        buttons = QHBoxLayout()
        self.buttons = buttons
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

    def set_english(self, enabled):
        self.language = "en" if enabled else None

    def edited(self):
        if self.mode == "preview":
            self.primary.setText("Copy")
            self.primary.setEnabled(bool(self.editor.toPlainText().strip()))

    def start(self, held=False, direct=False):
        if self.mode != "idle":
            self.showNormal()
            self.raise_()
            return
        if held and not chord_down():
            return
        if not model_ready():
            self.notify("Model missing. Run python -m app.dictation in the Voxis environment.")
            return
        self.direct = direct
        self.target = focused_target() if self.direct else None
        if held and not chord_down():
            self.target = None
            return
        self.live = LiveDecoder(self.language) if self.target else None
        self.offset = self.last_sample = 0
        self.remaining = ""
        self.inserted = False
        self.tail = None
        self.cancelled = Event()
        self.setWindowFlag(Qt.FramelessWindowHint, self.direct)
        self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, self.direct)
        self.setAttribute(Qt.WA_ShowWithoutActivating, self.direct)
        self.stop_audio()
        self.held = held
        self.mode = "recording"
        self.editor.hide()
        self.cancel.setText("×" if direct else "Cancel")
        self.cancel.setToolTip("Cancel pending words")
        self.primary.setText("■" if direct else "Finish")
        self.primary.setToolTip("Stop and finish typing")
        self.setMinimumWidth(0 if direct else 380)
        self.setStyleSheet("""
            QDialog { background: #192e43; }
            QLabel { color: #85e0db; }
            QPushButton { color: white; background: #36546c; border-radius: 6px;
                          min-width: 28px; min-height: 28px; }
        """ if direct else "")
        if direct:
            self.layout().setContentsMargins(6, 2, 6, 4)
            self.status.setFixedWidth(218)
            self.buttons.insertWidget(0, self.status)
        else:
            self.layout().setContentsMargins(11, 11, 11, 11)
        self.primary.setEnabled(True)
        self.status.setText("● Opening microphone…")
        self.adjustSize()
        if self.direct:
            area = QApplication.primaryScreen().availableGeometry()
            self.move(area.right() - self.width() - 20, area.bottom() - self.height() - 20)
            self.show()
        else:
            self.showNormal()
        try:
            self.recorder.start()
        except Exception:
            self.fail("Cannot record. Check the default microphone, Windows permissions and setup.")
            return
        self.started = monotonic()
        self.levels = "▁" * 7
        if self.escape:
            self.escape(True)
        self.timer.start(50)
        self.tick()

    def tick(self):
        if self.target and focused_target() != self.target:
            # A switch invalidates this recording even if focus later returns.
            self.target = None
        if self.mode == "recording":
            elapsed = int(monotonic() - self.started)
            if self.recorder.failed.is_set() or not self.recorder.stream.active:
                self.fail("Microphone interrupted. Check your device and try again.")
            elif elapsed >= LIMIT or (self.held and not chord_down()):
                self.advance()
            else:
                if self.direct:
                    level = self.recorder.level
                    strength = int(level * 7)
                    self.levels = self.levels[1:] + "▁▂▃▄▅▆▇█"[strength]
                    destination = "Live" if self.target else "Preview"
                    self.status.setText(f"{self.levels}  {destination}  {elapsed // 60}:{elapsed % 60:02d}")
                else:
                    self.status.setText(f"● Recording   {elapsed // 60}:{elapsed % 60:02d} / 2:00")
                if self.live:
                    self.poll_live()
        elif self.mode == "working" and self.job.done():
            if self.live:
                self.poll_live()
                return
            self.timer.stop()
            try:
                text = self.job.result()
            except Exception:
                self.fail("Transcription failed. Check the local model and dependencies.")
                return
            self.job = None
            self.preview(text)

    def poll_live(self):
        if self.job is not None:
            if not self.job.done():
                return
            try:
                delta = self.job.result()
            except Exception:
                self.fail("Live transcription failed. Check the local model.")
                return
            self.job = None
            if delta:
                held = self.held and self.mode == "recording"
                options = {"push_held": True} if held else {}
                if self.target and insert_text(self.target, delta, **options):
                    self.inserted = True
                else:
                    self.target = None
                    self.remaining += delta
            if self.mode == "working" and self.tail is None:
                if self.remaining or not self.inserted:
                    self.preview(self.remaining)
                else:
                    self.reject()
                return
        if self.mode == "working":
            self.submit_tail()
        else:
            samples = self.recorder.samples
            if samples - self.last_sample >= RATE * self.live.interval:
                frames = self.recorder.frames[self.offset:]
                self.offset += len(frames)
                self.last_sample = samples
                self.job = self.pool.submit(self.transcribe, frames, self.cancelled,
                                            live=self.live, final=False)

    def submit_tail(self):
        frames, self.tail = self.tail, None
        self.job = self.pool.submit(self.transcribe, frames, self.cancelled,
                                    live=self.live, final=True)

    def preview(self, text):
        if not text:
            self.fail("No speech detected. Try again.")
            return
        self.timer.stop()
        if self.escape:
            self.escape(False)
        self.target = self.live = None
        self.mode = "preview"
        self.restore_layout()
        self.status.setText("Review remaining words" if self.inserted else "Review your draft")
        self.cancel.setText("Discard")
        self.editor.setPlainText(text)
        self.editor.show()
        self.resize(460, 260)
        if self.direct:
            self.move(self.screen().availableGeometry().center() - self.rect().center())
            self.showNormal()
        self.editor.setFocus()

    def restore_layout(self):
        if self.direct:
            self.hide()
            self.setWindowFlag(Qt.FramelessWindowHint, False)
            self.setWindowFlag(Qt.WindowDoesNotAcceptFocus, False)
            self.setAttribute(Qt.WA_ShowWithoutActivating, False)
            self.setStyleSheet("")
            self.layout().insertWidget(0, self.status)
            self.status.setMinimumWidth(0)
            self.status.setMaximumWidth(16777215)
            self.layout().setContentsMargins(11, 11, 11, 11)

    def advance(self):
        if self.mode == "recording":
            frames = self.recorder.release()
            self.mode = "working"
            self.primary.setEnabled(False)
            self.status.setText("Transcribing locally…")
            if self.live:
                self.tail = frames[self.offset:]
                if self.job is None:
                    self.submit_tail()
            else:
                self.job = self.pool.submit(self.transcribe, frames, self.cancelled)
        elif self.mode == "preview":
            QApplication.clipboard().setText(self.editor.toPlainText())
            self.primary.setText("Copied")

    def fail(self, message):
        self.reject()
        self.notify(message)

    def reject(self):
        if self.escape:
            self.escape(False)
        if self.mode in ("recording", "working"):
            self.restore_layout()
        self.live = self.tail = None
        self.remaining = ""
        self.target = None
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
