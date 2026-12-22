"""Poll explicit Codex completion markers only for locally enabled threads."""
from threading import Event, Thread
from uuid import UUID

from PySide6.QtCore import QObject, Signal, Qt, QTimer

from app.playback import Reply
from read_previous import final_answer
from tools.codex_rpc import run


def changes(call, session, anchor, view="full"):
    """Scan back to the last known turn. Never replay history after a gap."""
    cursor = None
    fresh = []
    for _ in range(10):
        page = call("thread/turns/list", threadId=session, sortDirection="desc",
                    itemsView=view, limit=4, deferImages=True, cursor=cursor)
        for turn in page["data"]:
            if not turn.get("id"):
                raise ValueError("Unidentified turn")
            if turn["id"] == anchor:
                return fresh
            fresh.append(turn)
        cursor = page.get("nextCursor")
        if not cursor:
            break
    raise ValueError("Lost turn boundary")


def collect(call, session, anchor):
    metadata = changes(call, session, anchor, "notLoaded")
    if not any(turn.get("status") == "completed" for turn in metadata):
        return anchor, []
    fresh = changes(call, session, anchor)
    events = []
    for turn in reversed(fresh):
        # An unfinished turn can look interrupted to a second app-server.
        if turn.get("status") != "completed" or not isinstance(turn.get("completedAt"), int):
            continue
        anchor = turn["id"]
        text = final_answer(turn)
        if text:
            events.append((turn["completedAt"], Reply("codex", session, anchor,
                                                      "assistant", "final", text)))
    return anchor, events


class CodexMonitor(QObject):
    received = Signal(str, object, object)

    def __init__(self, playback, changed, warn):
        super().__init__()
        self.playback = playback
        self.changed = changed
        self.warn = warn
        self.active = {}
        self.pending = []
        self.flush_timer = QTimer(self)
        self.flush_timer.setSingleShot(True)
        self.flush_timer.timeout.connect(self.flush)
        self.received.connect(self.deliver, Qt.QueuedConnection)

    def command(self, action, session):
        if str(UUID(session)) != session:
            return "Invalid Codex thread."
        if action == "codex_off":
            self.disable(session)
            return "Automatic reading disabled."
        if session in self.active:
            return "Already watching this thread."
        stop = Event()
        self.active[session] = stop
        self.changed(len(self.active))
        Thread(target=self.watch, args=(session, stop), daemon=True).start()
        return "Starting automatic reading for this thread."

    def watch(self, session, stop):
        def monitor(call):
            first = call("thread/turns/list", threadId=session, sortDirection="desc",
                         itemsView="notLoaded", limit=1)
            anchor = first["data"][0]["id"]
            if not anchor:
                raise ValueError("Missing start marker")
            while not stop.wait(1):
                anchor, events = collect(call, session, anchor)
                if events:
                    self.received.emit(session, stop, events)

        try:
            run(monitor, timeout_seconds=None)
        except Exception:
            if not stop.is_set():
                self.received.emit(session, stop, None)

    def deliver(self, session, stop, events):
        if self.active.get(session) is not stop:
            return
        if events is None:
            self.disable(session)
            self.warn("Codex reading disconnected. Use $voxis start to reconnect.")
            return
        self.pending.extend((when, stop, reply) for when, reply in events)
        if len(self.active) == 1:
            self.flush()
        elif not self.flush_timer.isActive():
            self.flush_timer.start(1100)

    def flush(self):
        batch, self.pending = self.pending, []
        for _, token, reply in sorted(batch, key=lambda entry: entry[0]):
            if self.active.get(reply.session) is not token:
                continue
            try:
                self.playback.receive(reply)
            except ValueError as error:
                self.warn(str(error))

    def disable(self, session):
        token = self.active.pop(session, None)
        if token:
            token.set()
            self.pending = [entry for entry in self.pending if entry[1] is not token]
            self.changed(len(self.active))

    def close(self):
        for session in list(self.active):
            self.disable(session)
