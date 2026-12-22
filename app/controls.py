import ctypes
from ctypes.wintypes import MSG

from PySide6.QtCore import QAbstractNativeEventFilter, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QWidget,
)


PUSH_KEY = "Ctrl+Space"
PUSH_VK = 0x20  # VK_SPACE


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, callbacks):
        super().__init__()
        self.callbacks = {}
        self.failed = []
        self.api = ctypes.windll.user32
        for number, (key, callback) in enumerate(callbacks.items(), 0x5600):
            # MOD_NOREPEAT for every key. Only playback uses Ctrl+Alt.
            push = key == PUSH_KEY
            modifiers = 0x4002 if push else 0x4003
            vk = PUSH_VK if push else ord(key)
            if self.api.RegisterHotKey(None, number, modifiers, vk):
                self.callbacks[number] = callback
            else:
                self.failed.append(key if push else "Ctrl+Alt+" + key)
        QApplication.instance().installNativeEventFilter(self)

    def cancel_during_recording(self, callback):
        # Only claim Escape while a recording or its final decode is active.
        number = 0x5700
        if callback and number not in self.callbacks:
            if self.api.RegisterHotKey(None, number, 0x4000, 0x1B):
                self.callbacks[number] = callback
        elif not callback and number in self.callbacks:
            self.api.UnregisterHotKey(None, number)
            del self.callbacks[number]

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_dispatcher_MSG", b"windows_generic_MSG"):
            msg = MSG.from_address(int(message))
            if msg.message == 0x0312 and msg.wParam in self.callbacks:
                QTimer.singleShot(0, self.callbacks[msg.wParam])
                return True, 0
        return False, 0

    def close(self):
        QApplication.instance().removeNativeEventFilter(self)
        for number in self.callbacks:
            self.api.UnregisterHotKey(None, number)
        self.callbacks.clear()


class PlaybackBar(QWidget):
    def __init__(self, pause, stop, replay, dictate=None):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Voxis playback")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame = QFrame()
        frame.setObjectName("strip")
        outer.addWidget(frame)
        row = QHBoxLayout(frame)
        row.setContentsMargins(10, 7, 7, 7)
        row.setSpacing(3)
        self.setStyleSheet("""
            #strip { background: #192e43; border: 1px solid #486078; border-radius: 16px; }
            QLabel { color: #f5f8fc; font: 600 14px "Segoe UI"; }
            #wave { color: #85e0db; font: 16px "Segoe UI Symbol"; }
            QPushButton { color: #f5f8fc; font: 16px "Segoe MDL2 Assets";
                          border: none; border-radius: 10px; }
            QPushButton:hover { background: #36546c; }
            QPushButton#pause { background: #85e0db; color: #192e43; }
            QPushButton#pause:hover { background: #b3ede9; }
            QPushButton:pressed { background: #486078; }
        """)
        grip = QLabel("▂▅▇▄▂")
        grip.setObjectName("wave")
        self.title = QLabel("Voxis")
        self.title.setFixedWidth(64)
        for label in (grip, self.title):
            label.setCursor(Qt.OpenHandCursor)
            label.setToolTip("Drag to move")
            row.addWidget(label)

        def button(icon, hint, callback):
            control = QPushButton(icon)
            control.setFixedSize(34, 34)
            control.setToolTip(hint)
            control.setAccessibleName(hint)
            control.setCursor(Qt.PointingHandCursor)
            control.clicked.connect(callback)
            row.addWidget(control)
            return control

        self.pause = button("\ue769", "Pause", pause)
        self.pause.setObjectName("pause")
        self.stop = button("\ue71a", "Stop (Ctrl+Alt+S)", stop)
        self.replay = button("\ue72c", "Replay (Ctrl+Alt+R)", replay)
        if dictate is not None:
            self.mic = button("\ue720", "Dictate into preview", dictate)
        self.fold = button("\ue76b", "Collapse", self.toggle_size)
        self.dismiss = button("\ue711", "Hide controls", self.hide)
        self.active = False
        self.adjustSize()
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 20, area.bottom() - self.height() - 20)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()

    def toggle_size(self):
        compact = not self.title.isHidden()
        for control in (self.title, self.replay, self.dismiss):
            control.setHidden(compact)
        self.fold.setText("\ue76c" if compact else "\ue76b")
        hint = "Expand" if compact else "Collapse"
        self.fold.setToolTip(hint)
        self.fold.setAccessibleName(hint)
        self.adjustSize()
        area = self.screen().availableGeometry()
        self.move(min(self.x(), area.right() - self.width()), self.y())

    def set_status(self, status):
        if status not in ("Speaking", "Paused"):
            self.active = False
            self.hide()
            return
        paused = status == "Paused"
        self.title.setText("Paused" if paused else "Voxis")
        self.pause.setText("\ue768" if paused else "\ue769")
        hint = "Resume" if paused else "Pause"
        self.pause.setToolTip(hint)
        self.pause.setAccessibleName(hint)
        if not self.active:
            self.show()
        self.active = True
