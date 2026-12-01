"""One command for Demo Day: start the app server and the Cloudflare tunnel, then print the QR code.

Usage (from backend/):
    uv run python ../scripts/demo.py               # server + tunnel + QR
    uv run python ../scripts/demo.py --no-tunnel   # server only (LAN / laptop use)

What it does:
  1. Starts uvicorn on 127.0.0.1:<port> (with `caffeinate -dis -w <pid>` on macOS so the Mac never sleeps),
     with settings from backend/.env. If the app is already running on that port, it reuses it.
     Server output goes to backend/data/uvicorn.log so the terminal stays clear for the QR code.
  2. Waits until the app answers, then starts `cloudflared tunnel` and prints the
     https://….trycloudflare.com URL as a QR code (see scripts/tunnel.py).
  3. Keeps both alive: if the tunnel drops it is restarted (new URL, new QR); if the server stops it
     is restarted (up to 3 times).
Ctrl-C stops both.
"""

from __future__ import annotations

import argparse
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tunnel import port_open, run_tunnel  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1] / "backend"
LOG = BACKEND / "data" / "uvicorn.log"
MAX_SERVER_RESTARTS = 3


class Server:
    """uvicorn as a child process, restarted if it dies unexpectedly."""

    def __init__(self, port: int):
        self.port = port
        self.proc: subprocess.Popen | None = None
        self.stopping = False
        self.restarts = 0

    def cmd(self) -> list[str]:
        return [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(self.port)]

    def start(self) -> None:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        log = LOG.open("a", encoding="utf-8")
        log.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} demo.py starting server =====\n")
        log.flush()
        # Own session: a terminal Ctrl-C reaches only this script, which then stops the server in order.
        self.proc = subprocess.Popen(
            self.cmd(), cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        caffeinate = shutil.which("caffeinate")
        if caffeinate:  # keeps the Mac awake for as long as this server process lives
            subprocess.Popen([caffeinate, "-dis", "-w", str(self.proc.pid)])
        threading.Thread(target=self._watch, args=(self.proc,), daemon=True).start()

    def _watch(self, proc: subprocess.Popen) -> None:
        code = proc.wait()
        if self.stopping or proc is not self.proc:
            return
        if self.restarts >= MAX_SERVER_RESTARTS:
            print(f"\n!! The app server stopped (exit {code}) and was restarted {self.restarts} times already.")
            print(f"!! Look at {LOG}, fix it, then run this script again.\n", flush=True)
            return
        self.restarts += 1
        print(f"\n!! The app server stopped (exit {code}); restarting it (see {LOG}).\n", flush=True)
        time.sleep(2)
        if not self.stopping:
            self.start()

    def stop(self) -> None:
        self.stopping = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def wait_until_ready(port: int, server: Server | None, timeout: float = 180) -> bool:
    url = f"http://127.0.0.1:{port}/pin"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server and server.proc and server.proc.poll() is not None and server.restarts >= MAX_SERVER_RESTARTS:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(1)
    return False


def tail(path: Path, n: int = 20) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def _raise_interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-tunnel", action="store_true", help="start only the app server")
    ap.add_argument("--verbose", action="store_true", help="show all cloudflared log lines")
    args = ap.parse_args()
    signal.signal(signal.SIGTERM, _raise_interrupt)  # `kill <pid>` shuts down as cleanly as Ctrl-C

    server: Server | None = None
    try:
        if port_open(args.port):
            print(f"An app is already listening on :{args.port}; using it (this script will not stop it).")
        else:
            server = Server(args.port)
            print(f"Starting the app server on 127.0.0.1:{args.port} (log: {LOG}) …", flush=True)
            server.start()
        if not wait_until_ready(args.port, server):
            print(f"\nThe app did not come up on :{args.port}. Last lines of {LOG}:\n{tail(LOG)}", file=sys.stderr)
            raise SystemExit(1)
        print(f"App is up: http://127.0.0.1:{args.port}", flush=True)

        if args.no_tunnel:
            print("Server only (--no-tunnel). Ctrl-C to stop.", flush=True)
            while True:
                time.sleep(3600)

        if not shutil.which("cloudflared"):
            print("cloudflared not found: brew install cloudflared (or use --no-tunnel)", file=sys.stderr)
            raise SystemExit(1)
        while True:
            code = run_tunnel(args.port, args.verbose)
            print(f"\n!! Tunnel stopped (exit {code}). Restarting in 3 s; the URL and QR will change.\n", flush=True)
            time.sleep(3)
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            print("Stopping the app server …", flush=True)
            server.stop()
        print("Stopped.", flush=True)


if __name__ == "__main__":
    main()
