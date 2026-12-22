import json
import shutil
import subprocess
from threading import Timer
from uuid import uuid4


def connect(process):
    def send(**data):
        process.stdin.write(json.dumps(data) + "\n")
        process.stdin.flush()

    def call(method, **params):
        key = uuid4().hex
        send(id=key, method=method, params=params)
        for line in process.stdout:
            reply = json.loads(line)
            if reply.get("id") != key:
                continue
            if "error" in reply:
                raise RuntimeError(reply["error"]["message"])
            return reply["result"]
        raise RuntimeError("Codex stopped or timed out.")

    call("initialize", clientInfo={"name": "voxis_check", "version": "1.0"},
         capabilities={"experimentalApi": True})
    send(method="initialized")
    return call


def run(client, timeout_seconds=45):
    exe = shutil.which("codex.exe") or shutil.which("codex.cmd")
    if not exe:
        raise RuntimeError("Install Codex CLI and add it to PATH.")
    with subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          creationflags=subprocess.CREATE_NO_WINDOW, encoding="utf-8") as process:
        timeout = Timer(timeout_seconds, process.kill) if timeout_seconds else None
        if timeout:
            timeout.start()
        try:
            return client(connect(process))
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            if timeout:
                timeout.cancel()
