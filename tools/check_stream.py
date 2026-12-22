"""Local synthetic speech check. No microphone, keyboard, or recorded files."""
from threading import Event
from time import perf_counter

import numpy as np
from win32com.client import Dispatch

from app.dictation import RATE, Transcriber
from app.streaming import LiveDecoder


def synthesize(text):
    voice = Dispatch("SAPI.SpVoice")
    stream = Dispatch("SAPI.SpMemoryStream")
    fmt = Dispatch("SAPI.SpAudioFormat")
    fmt.Type = 18  # SAFT16kHz16BitMono
    stream.Format = fmt
    voice.AudioOutputStream = stream
    voice.Speak(text, 16)
    return np.frombuffer(bytes(stream.GetData()), dtype="<i2").astype("float32") / 32768


def main():
    transcribe = Transcriber()
    transcribe.preload()
    hello = synthesize("Hello.")
    for language in (None, "en"):
        decoder = LiveDecoder(language)
        n = int(decoder.interval * RATE)
        start = perf_counter()
        first = transcribe([hello[:n]], Event(), live=decoder, final=False)
        elapsed = perf_counter() - start
        tail = transcribe([hello[n:]], Event(), live=decoder, final=True)
        print(language or "auto", "first chunk", repr(first), "remaining", repr(tail),
              f"capture + first pass {decoder.interval + elapsed:.2f}s")
    samples = synthesize("Create a blue folder on the desktop. Add a small file inside the folder. "
                         "Now open the file and write a welcome message.")
    decoder = LiveDecoder()
    parts = []
    for i in range(0, len(samples), RATE):
        start = perf_counter()
        chunk = samples[i:i + RATE]
        delta = transcribe([chunk], Event(), live=decoder, final=False)
        print(f"{i//RATE+1}s  {perf_counter()-start:.2f}s  {delta!r}")
        parts.append(delta)
    if not any(parts[:-1]):
        raise SystemExit("No intermediate words produced.")
    parts.append(transcribe([], Event(), live=decoder, final=True))
    print("Output", "".join(parts))


if __name__ == "__main__":
    main()
