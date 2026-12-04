"""Start the SMARTS Streamlit server quietly if it is not already running.

Used by the Windows Task Scheduler task "SMARTS Dashboard Server" at logon.
"""

import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHONW = ROOT / "venv" / "Scripts" / "pythonw.exe"
LOG = ROOT / "server_autostart.log"
HOST = "127.0.0.1"
PORT = 1111


def port_open() -> bool:
    """Return True when something is already listening on the app port."""
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex((HOST, PORT)) == 0


def main() -> None:
    # Give Windows time to finish bringing up the network at logon.
    time.sleep(10)
    if port_open():
        return

    flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    flags |= subprocess.CREATE_NEW_PROCESS_GROUP
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n--- autostart {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        log.flush()
        subprocess.Popen(
            [str(PYTHONW), "-m", "streamlit", "run", "app.py"],
            cwd=str(ROOT),
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=True,
        )

    # Wait until the server is actually listening (up to a minute).
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if port_open():
            return
        time.sleep(1)
    with LOG.open("a", encoding="utf-8") as log:
        log.write("ERROR: server did not start within 60 seconds.\n")


if __name__ == "__main__":
    main()
