from dataclasses import replace

import pytest

from adapters.demo import SAMPLE, events
from app.playback import Playback


class Recorder:
    def __init__(self):
        self.calls = []

    def play(self, text):
        self.calls.append(text)

    def stop(self):
        self.calls.append(None)


def test_demo():
    speaker = Recorder()
    player = Playback(speaker)
    for event in events():
        player.receive(event)
    assert speaker.calls == [SAMPLE]
    player.replay()
    assert speaker.calls == [SAMPLE, None, SAMPLE]


def test_identity_and_authorship():
    speaker = Recorder()
    player = Playback(speaker)
    final = list(events())[1]
    for change in (dict(role="user"), dict(role="tool"), dict(state="cancelled"),
                   dict(session=""), dict(state="partial")):
        player.receive(replace(final, **change))
    assert not speaker.calls
    for change in ({}, dict(source="other"), dict(session="new"), dict(message_id="2")):
        player.receive(replace(final, **change))
    assert speaker.calls == [SAMPLE] * 4


@pytest.mark.parametrize("secret", ["password=example", "Bearer sample", "sk-abcdefghijklmnop"])
def test_private_warning(secret):
    speaker = Recorder()
    player = Playback(speaker)
    with pytest.raises(ValueError, match="credential") as error:
        player.read("Intro. " + secret)
    assert secret not in str(error.value)
    assert not speaker.calls
    assert player.last is None


def test_verbatim():
    speaker = Recorder()
    text = "Result\n    print(1)\nFailed. Retry?"
    Playback(speaker).read(text)
    assert speaker.calls == [text]
