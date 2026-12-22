"""In-memory microphone capture and offline transcription."""
from pathlib import Path
from threading import Event

MODEL = Path(__file__).resolve().parents[1] / ".models" / "base"
RATE = 16000
LIMIT = 120


def model_ready():
    return all((MODEL / name).is_file() for name in
               ("model.bin", "config.json", "tokenizer.json"))


class Recorder:
    def __init__(self):
        self.stream = None
        self.frames = []
        self.samples = 0
        self.level = 0
        self.failed = Event()

    def start(self):
        import sounddevice as sd

        self.frames.clear()
        self.samples = 0
        self.level = 0
        self.failed.clear()

        def capture(data, count, timing, status):
            if status.input_overflow:
                self.failed.set()
            self.frames.append(data.copy())
            self.samples += count
            self.level = min(1.0, float(abs(data).max()) * 8)

        self.stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                                     callback=capture)
        self.stream.start()

    def release(self):
        stream, self.stream = self.stream, None
        try:
            if stream is not None:
                stream.close(ignore_errors=True)
        finally:
            frames, self.frames = self.frames, []
        return frames


class Transcriber:
    def __init__(self):
        self.model = None

    def preload(self):
        if self.model is None and model_ready():
            from faster_whisper import WhisperModel
            self.model = WhisperModel(str(MODEL), device="cpu", compute_type="int8",
                                      local_files_only=True)

    def __call__(self, frames, cancelled, *, live=None, final=True):
        import numpy as np

        if cancelled.is_set() or (not frames and live is None):
            return ""
        audio = np.concatenate(frames).reshape(-1) if frames else np.empty(0, dtype="float32")
        self.preload()
        if cancelled.is_set():
            return ""
        if live is not None:
            return live.decode(self.model, audio, final, cancelled)
        segments, _ = self.model.transcribe(audio, vad_filter=True)
        parts = []
        for segment in segments:
            if cancelled.is_set():
                return ""
            parts.append(segment.text)
        return "".join(parts).strip()


if __name__ == "__main__":
    from faster_whisper.utils import download_model

    MODEL.mkdir(parents=True, exist_ok=True)
    download_model("base", output_dir=str(MODEL))
    if not model_ready():
        raise SystemExit("Model download incomplete. Retry while connected.")
    print("Voxis base model ready for offline dictation.")
