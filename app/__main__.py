import signal
import sys

from PySide6.QtCore import QObject, Signal, Qt, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from adapters.demo import events, SAMPLE
from adapters.codex import CodexMonitor
from app.bridge import Bridge, tray_action
from app.controls import Hotkeys, PlaybackBar, PUSH_KEY
from app.draft import Draft
from app.launch import instance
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
    guard = instance("tray")
    if guard is None:
        print("Voxis is already running in the system tray.")
        return 0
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
    def stop_all():
        monitor.pending.clear()
        worker.stop()

    stop = action("Stop\tCtrl+Alt+S", stop_all)
    action("Skip current reading", worker.skip)
    replay = action("Replay\tCtrl+Alt+R", playback.replay)
    draft = Draft(stop_all, lambda message: tray.showMessage("Voxis", message))
    draft.pool.submit(draft.transcribe.preload)
    english = menu.addAction("Faster live dictation (English only)")
    english.setCheckable(True)
    english.toggled.connect(draft.set_english)
    microphone = menu.addAction("Allow agents to start dictation")
    microphone.setCheckable(True)
    direct = menu.addAction(f"Type at cursor ({PUSH_KEY} and agent dictation)")
    direct.setCheckable(True)
    direct.setChecked(True)

    def show_count(count):
        disable.setEnabled(bool(count))
        disable.setText(f"Disable Codex reading ({count} active)")

    monitor = CodexMonitor(playback, show_count, lambda msg: tray.showMessage("Voxis", msg))
    disable = menu.addAction("Disable Codex reading")
    disable.triggered.connect(monitor.close)
    disable.triggered.connect(worker.stop)
    show_count(0)

    def handle(command, text):
        if command == "exit":
            # Allow the pipe to acknowledge the request before Qt tears it down.
            QTimer.singleShot(100, app.quit)
            return "Exiting"
        if command in ("codex_start", "codex_off"):
            return monitor.command(command, text)
        if command in ("stop", "off"):
            monitor.pending.clear()
        return tray_action(command, text, playback, draft, microphone.isChecked,
                           direct=direct.isChecked())

    bridge = Bridge(handle)
    if not bridge.isListening():
        microphone.setEnabled(False)
        menu.addAction("Agent connection unavailable").setEnabled(False)
    dictate = action("Dictate into preview", draft.start)
    bar = PlaybackBar(pause, stop, replay, dictate)
    restore = menu.addAction("Show playback controls")
    restore.setEnabled(False)
    restore.triggered.connect(bar.show)

    def push_to_talk():
        draft.start(held=True, direct=direct.isChecked())

    keys = Hotkeys({"S": stop, "R": replay, "V": read, PUSH_KEY: push_to_talk})
    if PUSH_KEY in keys.failed and instance("shortcut") is None:
        keys.failed.remove(PUSH_KEY)
    draft.escape = lambda active: keys.cancel_during_recording(draft.reject if active else None)
    if keys.failed:
        menu.addAction("Unavailable shortcuts — " + ", ".join(keys.failed)).setEnabled(False)
    menu.addSeparator()
    action("Exit", app.quit)
    tray.setContextMenu(menu)
    tray.setToolTip("Voxis")
    tray.show()
    app.aboutToQuit.connect(keys.close)
    app.aboutToQuit.connect(bridge.close)
    app.aboutToQuit.connect(monitor.close)
    app.aboutToQuit.connect(tray.hide)
    app.aboutToQuit.connect(draft.shutdown)
    app.aboutToQuit.connect(worker.close)
    if "--demo" in sys.argv:
        for event in events():
            playback.receive(event)
    return run_event_loop(app)


if __name__ == "__main__":
    sys.exit(main())
