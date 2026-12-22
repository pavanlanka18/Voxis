from types import SimpleNamespace

from app.streaming import LiveDecoder


def words(*tokens):
    return [SimpleNamespace(word=t, start=i / 2, end=(i+1) / 2) for i,t in enumerate(tokens)]


def test_only_agreed_prefix_and_final_tail():
    stream = LiveDecoder()
    assert stream.commit(words(" Make", " a", " red"), 1.5, False) == ""
    assert stream.commit(words(" Make", " a", " blue"), 2, False) == "Make a"
    assert stream.commit(words(" Make", " a", " blue", " folder"), 2, False) == " blue"
    assert stream.commit(words(" Make", " a", " blue", " folder."), 2, True) == " folder."


def test_repeated_words_are_preserved_without_overlap_echo():
    stream = LiveDecoder()
    phrase = words(" Go", " go", " go")
    assert stream.commit(phrase, 2, False) == ""
    assert stream.commit(phrase, 2, False) == "Go go go"
    assert stream.commit(phrase, 2, True) == ""


def test_clear_single_word_does_not_wait_for_second_pass():
    stream = LiveDecoder()
    hello = SimpleNamespace(word=" Hello", start=0, end=0.35, probability=0.85)
    assert stream.commit([hello], 0.65, False, paused=True) == "Hello"
    assert stream.commit([hello], 1.3, True, paused=True) == ""


def test_low_confidence_or_unfinished_words_still_wait():
    stream = LiveDecoder()
    hello = SimpleNamespace(word=" Hello", start=0, end=0.35, probability=0.55)
    assert stream.commit([hello], 0.65, False, paused=True) == ""
    hello.word = " Help"
    hello.end = 0.64
    hello.probability = 0.96
    assert stream.commit([hello], 0.65, False, paused=True) == ""
    assert stream.commit([hello], 1.3, True) == "Help"

