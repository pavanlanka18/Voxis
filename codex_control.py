"""Control the desktop app and the current Codex thread's reading subscription."""
import argparse
import os
import sys
import time

from PySide6.QtCore import QCoreApplication

from app.bridge import request
from app.launch import instance, wake


def exit_tray():
    result = request("exit")
    if result == "Voxis unavailable. Start the tray app.":
        if instance("tray") is not None:
            return "Voxis is already closed."
        sys.exit("Voxis is running but its control pipe is unavailable.")
    if result != "Exiting":
        sys.exit("Exit was not confirmed. Use Exit in the Voxis tray menu.")
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        time.sleep(0.1)
        if instance("tray") is not None:
            return "Voxis tray closed."
    sys.exit("Exit requested. Voxis is still shutting down.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["open", "start", "off", "exit", "terminate"])
    action = parser.parse_args().action
    app = QCoreApplication([])
    if action in ("exit", "terminate"):
        print(exit_tray())
        sys.exit(0)
    if action == "open":
        result = wake()
        if result != "Ready":
            sys.exit(result)
        print("Voxis is ready.")
        sys.exit(0)
    thread = os.environ.get("CODEX_THREAD_ID")
    if not thread:
        sys.exit("Run this control inside a Codex CLI thread.")
    result = wake("codex_" + action, thread)
    if result not in ("Starting automatic reading for this thread.",
                      "Already watching this thread.", "Automatic reading disabled."):
        sys.exit(result)
    print(result)
