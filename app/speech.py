from collections import deque
from queue import Empty, Queue
from threading import Thread


class SpeechWorker:
    def __init__(self, status):
        self.status = status
        self.commands = Queue()
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def play(self, text):
        self.commands.put(("play", text))

    def stop(self):
        self.commands.put(("stop", None))

    def skip(self):
        self.commands.put(("skip", None))

    def toggle_pause(self):
        self.commands.put(("pause", None))

    def close(self):
        self.commands.put(("exit", None))
        self.thread.join(timeout=3)

    def _run(self):
        import pythoncom
        from win32com.client import Dispatch

        pythoncom.CoInitialize()
        try:
            voice = Dispatch("SAPI.SpVoice")
            try:
                self._loop(voice)
            finally:
                del voice
        except Exception:
            self.status("Speech unavailable. Check Windows voice and audio settings.")
        finally:
            pythoncom.CoUninitialize()

    def _loop(self, voice):
        pending = deque()
        active = False
        paused = False
        stopping = False
        while True:
            try:
                if active and not paused:
                    # Stop wakes the queue immediately, even during long readings.
                    action, text = self.commands.get(timeout=0.025)
                else:
                    action, text = self.commands.get(block=paused or not pending)
            except Empty:
                if active:
                    if voice.WaitUntilDone(0):
                        active = False
                        self.status("Stopped" if stopping else "Ready")
                        stopping = False
                else:
                    voice.Speak(pending.popleft(), 1 | 16)  # Async, plain text
                    active = True
                    self.status("Speaking")
                continue

            if action == "play":
                pending.append(text)
            elif action == "pause":
                if active and not stopping:
                    if paused:
                        voice.Resume()
                    else:
                        voice.Pause()
                    paused = not paused
                    self.status("Paused" if paused else "Speaking")
            else:
                if action != "skip":
                    pending.clear()
                elif not active and pending:
                    pending.popleft()
                if active:
                    # Send a nonempty silent utterance with SAPI's purge flag.
                    voice.Speak(" ", 1 | 2 | 16)
                    if paused:
                        voice.Resume()
                        paused = False
                    stopping = True
                if action == "exit":
                    return
                if not active:
                    self.status("Stopped")
