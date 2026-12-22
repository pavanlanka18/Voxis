import signal
import sys

from PySide6.QtCore import QObject, Signal, Qt, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from adapters.demo import events, SAMPLE
from app.bridge import Bridge, tray_action
from app.controls import Hotkeys, PlaybackBar, PUSH_KEY
from app.draft import Draft
from app.playback import Playback
from app.speech import SpeechWorker


class Notifications(QObject):
    status = Signal(str)


def run_event_loop(app):
    # Qt can idle in native code indefinitely. Periodically return to Python
    # to process console interrupts, keeping Qt calls out of the signal handler.
    interrupted = False

    def request_exit(signum, frame):
        nonlocal interrupted
        interrupted = True

    def check_interrupt():
        if interrupted:
            app.quit()

    timer = QTimer()
    timer.timeout.connect(check_interrupt)
    previous = signal.signal(signal.SIGINT, request_exit)
    try:
        timer.start(100)
        return app.exec()
    finally:
        timer.stop()
        signal.signal(signal.SIGINT, previous)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        sys.exit("Voxis requires a Windows desktop with a system tray.")

    tray = QSystemTrayIcon(app.style().standardIcon(QStyle.SP_MediaVolume))
    menu = QMenu()
    state = menu.addAction("Voxis — Ready")
    state.setEnabled(False)
    menu.addSeparator()

    def update(message):
        state.setText(f"Voxis — {message}")
        tray.setToolTip(state.text())

    def action(label, callback):
        def invoke():
            try:
                callback()
            except ValueError as error:
                update(str(error))
                tray.showMessage("Voxis", str(error))
        menu.addAction(label).triggered.connect(invoke)
        return invoke

    def status_changed(message):
        update(message)
        bar.set_status(message)
        restore.setEnabled(bar.active)

    signals = Notifications()
    signals.status.connect(status_changed, Qt.QueuedConnection)
    worker = SpeechWorker(signals.status.emit)
    playback = Playback(worker)
    action("Play sample", lambda: playback.read(SAMPLE))
    read = action("Read copied text\tCtrl+Alt+V", lambda: playback.read(app.clipboard().text()))
    pause = action("Pause / Resume", worker.toggle_pause)
    stop = action("Stop\tCtrl+Alt+S", worker.stop)
    replay = action("Replay\tCtrl+Alt+R", playback.replay)
    draft = Draft(worker.stop, lambda message: tray.showMessage("Voxis", message))
    microphone = menu.addAction("Allow agents to start dictation")
    microphone.setCheckable(True)
    bridge = Bridge(lambda command, text: tray_action(
        command, text, playback, draft, microphone.isChecked))
    if not bridge.isListening():
        microphone.setEnabled(False)
        menu.addAction("Agent connection unavailable").setEnabled(False)
    direct = menu.addAction(f"Type at cursor on {PUSH_KEY}")
    direct.setCheckable(True)
    direct.setChecked(True)
    dictate = action("Dictate into preview", draft.start)
    bar = PlaybackBar(pause, stop, replay, dictate)
    restore = menu.addAction("Show playback controls")
    restore.setEnabled(False)
    restore.triggered.connect(bar.show)

    def push_to_talk():
        draft.start(held=True, direct=direct.isChecked())

    keys = Hotkeys({"S": stop, "R": replay, "V": read, PUSH_KEY: push_to_talk})
    if keys.failed:
        menu.addAction("Unavailable shortcuts — " + ", ".join(keys.failed)).setEnabled(False)
    menu.addSeparator()
    action("Exit", app.quit)
    tray.setContextMenu(menu)
    tray.setToolTip("Voxis")
    tray.show()
    app.aboutToQuit.connect(keys.close)
    app.aboutToQuit.connect(bridge.close)
    app.aboutToQuit.connect(tray.hide)
    app.aboutToQuit.connect(draft.shutdown)
    app.aboutToQuit.connect(worker.close)
    if "--demo" in sys.argv:
        for event in events():
            playback.receive(event)
    return run_event_loop(app)


if __name__ == "__main__":
    sys.exit(main())
