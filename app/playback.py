import re
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Reply:
    source: str
    session: str
    message_id: str
    role: str
    state: str
    text: str


class Speaker(Protocol):
    def play(self, text: str) -> None: ...
    def stop(self) -> None: ...


# Conservative guard for common credential formats, not a general secret scanner.
SENSITIVE = re.compile(
    r"-----BEGIN [\w ]*PRIVATE KEY-----|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{12,}|"
    r"\bbearer\s+\S+|"
    r"\b(?:password|passwd|api[-_ ]?key|(?:access[-_ ]?)?token|secret)"
    r"""["']?\s*[:=]\s*\S+""",
    re.IGNORECASE,
)


class Playback:
    def __init__(self, speaker: Speaker):
        self.speaker = speaker
        self.seen = set()
        self.last = None

    def receive(self, event: Reply):
        key = (event.source, event.session, event.message_id)
        if event.role != "assistant" or event.state != "final":
            return
        if not all(key) or key in self.seen:
            return
        self.seen.add(key)
        self.read(event.text)

    def read(self, text: str):
        if not text.strip():
            raise ValueError("No text to read.")
        if SENSITIVE.search(text):
            raise ValueError("Reading blocked. Possible credential detected.")
        self.last = text
        self.speaker.play(text)

    def replay(self):
        if self.last is None:
            raise ValueError("Nothing to replay yet.")
        self.speaker.stop()
        self.speaker.play(self.last)
