import subprocess
import sys


def test_ctrl_c_exits_idle_qt_loop_and_runs_cleanup():
    # Raise SIGINT only in this child, never in the user's terminal or pytest.
    code = """
import signal
from PySide6.QtCore import QCoreApplication, QTimer
from app.__main__ import run_event_loop

app = QCoreApplication([])
previous = signal.getsignal(signal.SIGINT)
cleanup = []
app.aboutToQuit.connect(lambda: cleanup.append(True))
QTimer.singleShot(50, lambda: signal.raise_signal(signal.SIGINT))
assert run_event_loop(app) == 0
assert cleanup == [True]
assert signal.getsignal(signal.SIGINT) == previous
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=10)
