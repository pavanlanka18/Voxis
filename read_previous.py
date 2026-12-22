"""On-demand local reading for the Codex skill. Never print conversation text."""
import os
import sys

from PySide6.QtCore import QCoreApplication

from app.bridge import request
from tools.codex_rpc import run


def final_answer(previous):
    if previous.get("status") != "completed":
        return None
    answers = [item.get("text") for item in previous.get("items", [])
               if item.get("type") == "agentMessage" and item.get("phase") == "final_answer"]
    if len(answers) == 1 and isinstance(answers[0], str) and answers[0].strip():
        return answers[0]
    return None


def previous_reply(turns):
    # A separate app-server sees a persisted, still-running turn as interrupted.
    # Require the invocation turn plus exactly its immediate predecessor.
    if len(turns) != 2 or turns[0].get("status") not in ("inProgress", "interrupted"):
        return None
    return final_answer(turns[1])


def resolve(call):
    thread = os.environ.get("CODEX_THREAD_ID")
    if not thread:
        return None
    result = call("thread/turns/list", threadId=thread, sortDirection="desc",
                  itemsView="full", limit=2, deferImages=True)
    return previous_reply(result["data"])


def main():
    app = QCoreApplication([])
    try:
        text = run(resolve)
        if not text:
            sys.exit("No unambiguous previous completed reply. Use manual reading.")
        result = request("read", text)
    except Exception:
        sys.exit("Cannot verify this Codex reply or reach Voxis. Use manual reading.")
    if result != "Queued":
        sys.exit(result)
    print("Queued")


if __name__ == "__main__":
    main()
