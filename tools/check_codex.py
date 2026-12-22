"""Opt-in live check. Run with the Voxis tray open and Codex MCP configured."""
from uuid import uuid4

from codex_rpc import run


def check(call):
    thread = call("thread/start", ephemeral=True, sandbox="read-only")
    thread_id = thread["thread"]["id"]

    def tool(name, expected, **arguments):
        result = call("mcpServer/tool/call", threadId=thread_id, server="voxis",
                      tool=name, arguments=arguments)
        if result.get("isError") or not any(
                item.get("text") == expected for item in result.get("content", [])):
            raise RuntimeError(f"{name} failed: {result.get('content', [])}")
        print(name, expected)

    message_id = uuid4().hex
    tool("voxis_read", "No matching completed reply in this session.")
    tool("voxis_reply", "Reply available.", message_id=message_id,
         text="Voxis is connected to Codex.")
    tool("voxis_read", "Queued", message_id=message_id)


if __name__ == "__main__":
    run(check)
