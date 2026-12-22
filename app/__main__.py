import sys

from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from adapters.demo import events, SAMPLE
from app.controls import Hotkeys, PlaybackBar
from app.draft import Draft
from app.playback import Playback
from app.speech import SpeechWorker


class Notifications(QObject):
    status = Signal(str)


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
    dictate = action("Dictate a prompt\tHold Ctrl+Alt+M", draft.start)
    bar = PlaybackBar(pause, stop, replay, dictate)
    restore = menu.addAction("Show playback controls")
    restore.setEnabled(False)
    restore.triggered.connect(bar.show)

    keys = Hotkeys({"S": stop, "R": replay, "V": read, "M": lambda: draft.start(held=True)})
    if keys.failed:
        menu.addAction("Unavailable shortcuts — " + ", ".join(keys.failed)).setEnabled(False)
    menu.addSeparator()
    action("Exit", app.quit)
    tray.setContextMenu(menu)
    tray.setToolTip("Voxis")
    tray.show()
    app.aboutToQuit.connect(keys.close)
    app.aboutToQuit.connect(draft.shutdown)
    app.aboutToQuit.connect(worker.close)
    if "--demo" in sys.argv:
        for event in events():
            playback.receive(event)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
