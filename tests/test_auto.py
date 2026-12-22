from threading import Event
from unittest.mock import Mock
from uuid import uuid4

import pytest
from PySide6.QtWidgets import QApplication

from adapters.codex import CodexMonitor, collect
from app.playback import Playback, Reply


def turn(number, text="Same", status="completed"):
    return {"id": str(number), "status": status, "completedAt": number,
            "items": [{"type": "agentMessage", "phase": "final_answer", "text": text}]}


def history(rows):
    def read(method, **params):
        assert method == "thread/turns/list"
        index = int(params["cursor"] or 0)
        page = rows[index:index + 4]
        if params["itemsView"] == "notLoaded":
            page = [dict(row, items=[]) for row in page]
        return {"data": page, "nextCursor": str(index + 4) if index + 4 < len(rows) else None}
    return read


def test_no_history_and_no_partial():
    rows = [turn(1, status="interrupted"), turn(0)]
    read = Mock(side_effect=history(rows))
    assert collect(read, "a", "0") == ("0", [])
    assert read.call_count == 1
    assert read.call_args.kwargs["itemsView"] == "notLoaded"
    rows[0] = turn(1)
    anchor, batch = collect(read, "a", "0")
    assert anchor == "1" and len(batch) == 1
    assert collect(read, "a", anchor) == (anchor, [])


def test_skip_cancelled_ambiguous_and_tools():
    rows = [turn(6, "Final"), turn(5, status="interrupted"), turn(4, status="failed"),
            turn(3), turn(2), turn(1), turn(0)]
    rows[3]["items"] *= 2
    rows[4]["items"][0]["phase"] = "commentary"
    rows[5]["items"][0]["type"] = "userMessage"
    rows[0]["items"].append({"type": "commandExecution", "text": "not speech"})
    anchor, batch = collect(history(rows), "a", "0")
    assert anchor == "6"
    assert [reply.text for _, reply in batch] == ["Final"]


def test_lost_anchor_does_not_replay():
    with pytest.raises(ValueError):
        collect(history([turn(3)]), "a", "missing")


def test_ten_replies_each_two_sessions_and_reconnect():
    app = QApplication.instance() or QApplication([])
    speaker = Mock()
    monitor = CodexMonitor(Playback(speaker), Mock(), Mock())
    monitor.active = {"a": Event(), "b": Event()}
    for session, offset in [("b", 1), ("a", 0)]:
        rows = [turn(i, str(i)) for i in reversed(range(2 + offset, 22, 2))] + [turn(0)]
        _, batch = collect(history(rows), session, "0")
        for _ in range(2):
            monitor.deliver(session, monitor.active[session], batch)
    monitor.flush()
    assert [int(c.args[0]) for c in speaker.play.call_args_list] == list(range(2, 22))
    old = monitor.active["a"]
    monitor.disable("a")
    assert old.is_set()
    monitor.active["a"] = Event()
    monitor.deliver("a", old, [(25, Reply("codex", "a", "25", "assistant", "final", "Late"))])
    monitor.flush()
    assert speaker.play.call_count == 20
    monitor.close()


def test_start_off_and_private_warning(monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("adapters.codex.Thread.start", lambda self: None)
    speaker, warn = Mock(), Mock()
    monitor = CodexMonitor(Playback(speaker), Mock(), warn)
    session = str(uuid4())
    monitor.command("codex_start", session)
    token = monitor.active[session]
    assert "Already" in monitor.command("codex_start", session)
    monitor.deliver(session, token, [(1, Reply("codex", session, "1", "assistant", "final",
                                              "password=example"))])
    speaker.play.assert_not_called()
    warn.assert_called_once()
    monitor.command("codex_off", session)
    assert not monitor.active and token.is_set()
