from unittest.mock import Mock

import pytest

from read_previous import previous_reply, resolve


FINAL = {"type": "agentMessage", "phase": "final_answer", "text": "Result.\nFailed. Retry?"}


def turns(*items):
    return [{"status": "interrupted", "items": []},
            {"status": "completed", "items": list(items)}]


def test_reads_only_original_final(monkeypatch):
    monkeypatch.setenv("CODEX_THREAD_ID", "current")
    call = Mock(return_value={"data": turns(
        dict(FINAL, phase="commentary"), dict(FINAL, type="userMessage"), FINAL)})
    assert resolve(call) == FINAL["text"]
    call.assert_called_once_with("thread/turns/list", threadId="current", limit=2,
                                 itemsView="full", sortDirection="desc", deferImages=True)


def test_missing_thread_never_queries_other_history(monkeypatch):
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    call = Mock()
    assert resolve(call) is None
    call.assert_not_called()


@pytest.mark.parametrize("history", [
    [], turns(), turns(FINAL, FINAL), turns(dict(FINAL, text=" ")),
    turns(dict(FINAL, phase="commentary")), turns(FINAL)[1:],
    [{"status": "completed"}, turns(FINAL)[1]],
    [{"status": "inProgress"}, dict(turns(FINAL)[1], status="interrupted")],
])
def test_no_stale_or_ambiguous_readings(history):
    assert previous_reply(history) is None
