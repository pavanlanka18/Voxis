"""A stdio process owns one conversation. No caller-selectable session IDs."""
from mcp.server.fastmcp import FastMCP
from PySide6.QtCore import QCoreApplication

from app.bridge import request
from app.launch import wake
from app.playback import SENSITIVE


def build_server(send=wake):
    server = FastMCP("Voxis", log_level="ERROR")
    automatic = False
    latest = None
    seen = set()

    @server.tool()
    async def voxis_reply(message_id: str, text: str) -> str:
        """Supply an exact completed assistant reply with a stable ID. Never reconstruct text."""
        nonlocal latest
        if not message_id.strip() or len(message_id) > 256 or not text.strip():
            latest = None
            return "Missing reply or ID."
        if message_id in seen:
            if latest and latest[0] == message_id and latest[1] != text:
                latest = None
                return "Ambiguous reply."
            return "Duplicate ignored."
        seen.add(message_id)
        if SENSITIVE.search(text) or len(text.encode()) > 240000:
            latest = None
            return "Reading blocked."
        latest = (message_id, text)
        return send("read", text) if automatic else "Reply available."

    @server.tool()
    async def voxis_read(message_id: str | None = None) -> str:
        """Read the last supplied reply, optionally requiring its exact ID."""
        if not latest or (message_id is not None and message_id != latest[0]):
            return "No matching completed reply in this session."
        return send("read", latest[1])

    @server.tool()
    async def voxis_start() -> str:
        """Enable automatic speech for future completed replies supplied to this session."""
        nonlocal automatic
        result = send("ping")
        if result != "Ready":
            return result
        automatic = True
        return "Automatic reading enabled for this session."

    @server.tool()
    async def voxis_stop() -> str:
        """Finish active dictation, stop desktop playback and clear the speech queue."""
        return send("stop")

    @server.tool()
    async def voxis_listen() -> str:
        """Start local live typing after tray opt-in. Stop finishes pending words. Returns no transcript."""
        return send("listen")

    @server.tool()
    async def voxis_off() -> str:
        """Disable this session's automatic reading and stop desktop playback and recording."""
        nonlocal automatic, latest
        automatic = False
        latest = None
        return send("off")

    return server


def main():
    app = QCoreApplication([])
    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
