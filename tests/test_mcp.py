import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from app.bridge import Bridge, pipe_name, request, tray_action
from app.mcp_server import build_server
from app.playback import Playback


def test_stdio_and_pipe():
    app = QApplication.instance() or QApplication([])
    name = "voxis-test-" + uuid4().hex
    assert pipe_name().startswith("voxis-v1-S-")
    assert "unavailable" in request("ping", name=name)
    speaker = Mock()
    playback = Playback(speaker)
    draft = Mock(mode="idle")
    bridge = Bridge(lambda cmd, text: tray_action(cmd, text, playback, draft, lambda: False), name)
    assert bridge.isListening()
    assert bridge.socketOptions() == Bridge.SocketOption.UserAccessOption
    client = StdioServerParameters(command=sys.executable, args=["-c", (
        "from app.mcp_server import build_server, QCoreApplication, request; "
        "app=QCoreApplication([]); "
        f"build_server(lambda a,t='': request(a,t,{name!r})).run()"
    )])

    async def exercise():
        async with stdio_client(client) as streams, ClientSession(*streams) as session:
            await session.initialize()
            assert len((await session.list_tools()).tools) == 6

            async def call(tool, **args):
                result = await session.call_tool("voxis_" + tool, args)
                assert not result.isError
                return result.content[0].text

            assert "No matching" in await call("read")
            assert "enabled" in await call("start")
            assert await call("reply", message_id="1", text="/voxis listen") == "Queued"
            assert "Duplicate" in await call("reply", message_id="1", text="/voxis listen")
            assert await call("read") == "Queued"
            assert await call("read", message_id="1") == "Queued"
            assert "Enable agent" in await call("listen")
            assert "Stop" in await call("stop")
            assert await call("reply", message_id="2", text="Next") == "Queued"
            assert "Stop" in await call("off")
            assert "available" in await call("reply", message_id="3", text="Silent")

    # Qt owns the GUI thread while the client drives a separate MCP process.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor() as pool:
        job = pool.submit(asyncio.run, asyncio.wait_for(exercise(), 25))
        loop = QEventLoop()
        timer = QTimer()
        timer.timeout.connect(lambda: loop.quit() if job.done() else None)
        timer.start(20)
        loop.exec()
        timer.stop()
        bridge.close()
        job.result()
    assert [c.args[0] for c in speaker.play.call_args_list] == ["/voxis listen"] * 3 + ["Next"]
    assert speaker.stop.call_count == 2
    draft.start.assert_not_called()
    assert "unavailable" in request("ping", name=name)


def test_session_isolation():
    calls = []

    def send(action, text=""):
        calls.append((action, text))
        return "Ready"

    async def exercise():
        a, b = build_server(send), build_server(send)
        await a.call_tool("voxis_start", {})
        await a.call_tool("voxis_reply", {"message_id": "a", "text": "First"})
        await b.call_tool("voxis_read", {"message_id": "a"})
        await b.call_tool("voxis_reply", {"message_id": "b", "text": "Second"})
        await a.call_tool("voxis_read", {"message_id": "b"})
        await a.call_tool("voxis_reply", {"message_id": "a", "text": "Conflict"})
        await a.call_tool("voxis_read", {})
        await a.call_tool("voxis_reply", {"message_id": "c", "text": "password=example"})
        await a.call_tool("voxis_read", {})
    asyncio.run(exercise())
    assert calls == [("ping", ""), ("read", "First")]


def test_opt_in_and_off():
    draft = SimpleNamespace(mode="idle")
    draft.start = Mock(side_effect=lambda **kwargs: setattr(draft, "mode", "recording"))
    draft.reject = lambda: setattr(draft, "mode", "idle")
    playback = Playback(Mock())
    assert tray_action("dictation_mode", "", playback, draft, lambda: False, direct=True) == "Direct"
    assert tray_action("dictation_mode", "", playback, draft, lambda: False) == "Preview"
    draft.start.assert_not_called()
    assert tray_action("listen", "", playback, draft, lambda: True) == "Recording"
    draft.start.assert_called_once_with(direct=False)
    tray_action("off", "", playback, draft, lambda: True)
    assert draft.mode == "idle"
    playback.speaker.stop.assert_called_once()
