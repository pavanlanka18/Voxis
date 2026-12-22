"""One bounded JSON request per user-restricted Windows named pipe connection."""
import json

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket

LIMIT = 256 * 1024
TIMEOUT = 3000


def pipe_name():
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    return "voxis-v1-" + win32security.ConvertSidToStringSid(sid)


class Bridge(QLocalServer):
    def __init__(self, handle, name=None):
        super().__init__()
        self.handle = handle
        self.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.newConnection.connect(self.accept_clients)
        self.listen(name or pipe_name())

    def accept_clients(self):
        while self.hasPendingConnections():
            client = self.nextPendingConnection()
            client.setReadBufferSize(LIMIT + 1)
            client.disconnected.connect(client.deleteLater)
            timeout = QTimer(client)
            timeout.setSingleShot(True)
            timeout.timeout.connect(client.abort)
            timeout.start(TIMEOUT)
            client.readyRead.connect(lambda c=client: self.receive(c))
            self.receive(client)

    def receive(self, client):
        if client.property("handled"):
            return
        if client.bytesAvailable() > LIMIT:
            client.abort()
            return
        if not client.canReadLine():
            return
        client.setProperty("handled", True)
        try:
            msg = json.loads(bytes(client.readLine()))
            if not isinstance(msg, dict) or set(msg) != {"action", "text"}:
                raise ValueError
            action, text = msg["action"], msg["text"]
            if action not in ("read", "listen", "stop", "off", "ping", "push",
                              "codex_start", "codex_off", "dictation_mode", "exit") or not isinstance(text, str):
                raise ValueError
            result = self.handle(action, text)
        except Exception:
            result = "Request rejected."
        client.write(json.dumps(result).encode() + b"\n")
        client.disconnectFromServer()


def request(action, text="", name=None):
    data = json.dumps({"action": action, "text": text}, ensure_ascii=False).encode() + b"\n"
    if len(data) > LIMIT:
        return "Request too large."
    socket = QLocalSocket()
    try:
        socket.connectToServer(name or pipe_name())
        if not socket.waitForConnected(TIMEOUT):
            return "Voxis unavailable. Start the tray app."
        if socket.write(data) != len(data):
            return "Request failed."
        socket.flush()
        if not socket.canReadLine():
            socket.waitForReadyRead(TIMEOUT)
        if socket.canReadLine():
            return json.loads(bytes(socket.readLine()))
        return "No response from Voxis."
    finally:
        socket.abort()


def tray_action(action, text, playback, draft, mic_allowed, *, direct=False):
    if action == "ping":
        return "Ready"
    if action == "dictation_mode":
        return "Direct" if direct else "Preview"
    if action == "push":
        import win32gui
        from app.draft import chord_down

        if not chord_down() or str(win32gui.GetForegroundWindow()) != text:
            return "Ready. Hold Ctrl+Space again."
        draft.start(held=True, direct=direct)
        return "Recording" if draft.mode == "recording" else "Recording unavailable."
    if action == "read":
        try:
            playback.read(text)
        except ValueError as error:
            return str(error)
        return "Queued"
    if action == "listen":
        if not mic_allowed():
            return "Enable agent microphone access in the Voxis tray first."
        if draft.mode != "idle":
            return "Dictation or preview already open."
        draft.start(direct=direct)
        return "Recording" if draft.mode == "recording" else "Microphone unavailable."
    if action in ("stop", "off"):
        playback.speaker.stop()
        if action == "stop" and draft.mode == "recording":
            draft.advance()
        if action == "off" and draft.mode in ("recording", "working"):
            draft.reject()
        return "Stop requested"
    return "Unsupported action."
