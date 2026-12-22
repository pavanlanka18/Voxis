"""One append-only transcription stream per microphone session."""
from app.dictation import RATE


class LiveDecoder:
    interval = 0.65

    def __init__(self, language=None):
        self.audio = None
        self.previous = []
        self.boundary = 0.0
        self.written = False
        self.language = language

    def decode(self, model, samples, final, cancelled):
        import numpy as np

        self.audio = samples if self.audio is None else np.concatenate((self.audio, samples))
        if not self.audio.size:
            return ""
        # A brief pause after a clear word can replace a second model pass.
        tail = self.audio[-int(0.12 * RATE):]
        paused = len(tail) >= int(0.12 * RATE) and np.mean(tail * tail) < 0.005 ** 2
        segments, info = model.transcribe(
            self.audio, language=self.language, beam_size=1, word_timestamps=True, temperature=0.0,
            condition_on_previous_text=False, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
        )
        words = []
        for segment in segments:
            if cancelled.is_set():
                return ""
            words.extend(segment.words or [])
        if words and info.language_probability >= 0.8:
            self.language = info.language
        return self.commit(words, len(self.audio) / RATE, final, paused=paused)

    def commit(self, words, seconds, final, *, paused=False):
        # Keep the tail revisable. Word timings refer to the current audio window.
        words = [w for w in words if (w.start + w.end) / 2 > self.boundary]
        count = 0
        for word in words:
            confirmed = (count < len(self.previous)
                         and word.word.strip().casefold() == self.previous[count])
            clear_pause = paused and word.end <= seconds - 0.10 and word.probability >= 0.80
            if not final and not clear_pause and (word.end > seconds - 0.25 or not confirmed):
                break
            count += 1
        self.previous = [w.word.strip().casefold() for w in words[count:]]
        if not count:
            if not words and seconds > 8 and self.audio is not None:
                self.audio = self.audio[-RATE:].copy()
                self.boundary = 0.0
            return ""
        delta = "".join(w.word for w in words[:count])
        if not self.written:
            delta = delta.lstrip()
        self.written |= bool(delta)
        self.boundary = words[count - 1].end
        if seconds > 8 and self.audio is not None:
            # Retain a second of confirmed audio as context for the overlap.
            cut = max(0, int((self.boundary - 1) * RATE))
            self.audio = self.audio[cut:].copy()
            self.boundary -= cut / RATE
        return delta
