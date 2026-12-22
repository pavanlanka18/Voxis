"""Start one desktop instance on demand. Never retry a delivered action."""
from pathlib import Path
import subprocess
import sys
import time

import win32api
import win32event
import winerror


def instance(name):
    handle = win32event.CreateMutex(None, False, "Local\\Voxis-" + name)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        handle.Close()
        return None
    return handle


def spawn_tray():
    root = Path(__file__).resolve().parents[1]
    python = Path(sys.executable).with_name("pythonw.exe")
    return subprocess.Popen([str(python), "-m", "app"], cwd=root,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)


def wake(action="ping", text=""):
    from app.bridge import request

    if action not in ("ping", "listen", "read", "codex_start", "push"):
        return request(action, text)
    status = request("ping")
    if status == "Voxis unavailable. Start the tray app.":
        try:
            spawn_tray()
        except OSError:
            return "Cannot start Voxis. Check the Python environment."
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            time.sleep(0.1)
            status = request("ping")
            if status == "Ready":
                break
    if action == "ping" or status != "Ready":
        return status
    return request(action, text)
