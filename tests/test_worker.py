from queue import Queue
from threading import Event

import pytest

from app.speech import SpeechWorker


def test_stop_waits_for_silence_and_discards_queue(monkeypatch):
    done = Event()
    polled = Event()
    statuses = Queue()
    spoken = []

    class Voice:
        purged = False

        def Speak(self, text, flags):
            self.purged = bool(flags & 2)
            if not self.purged:
                spoken.append(text)

        def WaitUntilDone(self, milliseconds):
            if self.purged:
                polled.set()
            return done.is_set()

    monkeypatch.setattr(SpeechWorker, "_run", lambda self: self._loop(Voice()))
    worker = SpeechWorker(statuses.put)
    try:
        worker.play("active")
        assert statuses.get(timeout=2) == "Speaking"
        worker.play("discard")
        worker.stop()
        assert polled.wait(2)
        assert statuses.empty()
        done.set()
        assert statuses.get(timeout=2) == "Stopped"
        worker.play("fresh")
        assert statuses.get(timeout=2) == "Speaking"
        assert spoken == ["active", "fresh"]
    finally:
        worker.close()


@pytest.mark.parametrize("skip", [False, True])
def test_worker_interrupts_and_restarts(monkeypatch, skip):
    started = Queue()

    class Voice:
        def Speak(self, text, flags):
            self.done = bool(flags & 2)
            started.put((text, flags))

        def WaitUntilDone(self, milliseconds):
            return self.done

    monkeypatch.setattr(SpeechWorker, "_run", lambda self: self._loop(Voice()))
    worker = SpeechWorker(lambda message: None)
    try:
        worker.play("First")
        assert started.get(timeout=2) == ("First", 17)
        worker.play("Queued")
        if skip:
            worker.skip()
        else:
            worker.stop()
            worker.play("First")
        assert started.get(timeout=2) == (" ", 19)
        assert started.get(timeout=2) == ("Queued" if skip else "First", 17)
    finally:
        worker.close()
    assert not worker.thread.is_alive()


def test_pause_resume_and_stop_while_paused(monkeypatch):
    calls = Queue()

    class Voice:
        def Speak(self, text, flags):
            self.done = bool(flags & 2)
            calls.put("purge" if self.done else text)

        def Pause(self):
            calls.put("pause")

        def Resume(self):
            calls.put("resume")

        def WaitUntilDone(self, milliseconds):
            return self.done

    monkeypatch.setattr(SpeechWorker, "_run", lambda self: self._loop(Voice()))
    worker = SpeechWorker(lambda message: None)
    try:
        worker.play("sample")
        assert calls.get(timeout=2) == "sample"
        for expected in ("pause", "resume", "pause"):
            worker.toggle_pause()
            assert calls.get(timeout=2) == expected
        worker.stop()
        worker.play("next")
        for expected in ("purge", "resume", "next"):
            assert calls.get(timeout=2) == expected
    finally:
        worker.close()
