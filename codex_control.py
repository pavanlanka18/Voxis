"""Opt in or out using only the current Codex shell's thread identity."""
import argparse
import os
import sys

from PySide6.QtCore import QCoreApplication

from app.bridge import request


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "off"])
    action = parser.parse_args().action
    app = QCoreApplication([])
    thread = os.environ.get("CODEX_THREAD_ID")
    if not thread:
        sys.exit("Run this control inside a Codex CLI thread.")
    result = request("codex_" + action, thread)
    if result not in ("Starting automatic reading for this thread.",
                      "Already watching this thread.", "Automatic reading disabled."):
        sys.exit(result)
    print(result)
