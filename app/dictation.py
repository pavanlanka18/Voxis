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
        self.failed = Event()

    def start(self):
        import sounddevice as sd

        self.frames.clear()
        self.failed.clear()

        def capture(data, count, timing, status):
            if status.input_overflow:
                self.failed.set()
            self.frames.append(data.copy())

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

    def __call__(self, frames, cancelled):
        import numpy as np

        if not frames or cancelled.is_set():
            return ""
        audio = np.concatenate(frames).reshape(-1)
        if self.model is None:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(str(MODEL), device="cpu", compute_type="int8",
                                      local_files_only=True)
        if cancelled.is_set():
            return ""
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
