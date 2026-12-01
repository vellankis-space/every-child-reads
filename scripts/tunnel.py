"""Start a Cloudflare quick tunnel and print its https://….trycloudflare.com URL as a QR code.

Usage (from backend/, with uvicorn already running on :8000):
    uv run python ../scripts/tunnel.py [--port 8000] [--verbose]
    uv run python ../scripts/tunnel.py --show https://ecr.example.org   # QR for any URL, no tunnel

Scan the QR with the phone camera to open the app over HTTPS (needed for the microphone).
After the URL appears, only cloudflared warnings and errors are shown so the QR stays on screen
(--verbose shows everything). Ctrl-C stops the tunnel; the URL changes the next time it starts.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import qrcode

URL_RE = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")
PROBLEM_RE = re.compile(r"\s(ERR|WRN)\s")


# Fixed xterm-256 cube colours: pure black / pure white whatever the terminal theme. (ANSI 30/107 are
# theme colours, e.g. blue-grey "black" in macOS Terminal's Clear Dark.)
_QR_DARK, _QR_LIGHT = 16, 231


def qr_rows(url: str) -> list[str]:
    """The QR as terminal rows, two modules per character row, dark on light.

    Each cell's background is the top module and a lower half block `▄` in the foreground is the bottom
    one (a plain space when both match). Terminals that draw block glyphs from the font (macOS
    Terminal with SF Mono) leave part of the cell uncovered: in SF Mono the glyphs stop 15% short of
    the top of the line. That strip always shows the top module's own colour, so no light seams cut
    through dark modules (seams through the finder squares stop phone cameras locking on).
    """
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4)  # 4 = spec quiet zone
    qr.add_data(url)
    qr.make(fit=True)
    m = qr.get_matrix()
    if len(m) % 2:
        m.append([False] * len(m[0]))
    colour = {True: _QR_DARK, False: _QR_LIGHT}
    rows = []
    for top, bottom in zip(m[0::2], m[1::2], strict=True):
        cells = []
        for t, b in zip(top, bottom, strict=True):
            bg = f"\x1b[48;5;{colour[t]}m"
            cells.append(f"{bg} " if t == b else f"{bg}\x1b[38;5;{colour[b]}m▄")
        rows.append("".join(cells) + "\x1b[0m")
    return rows


def render_qr(url: str, out=sys.stdout) -> None:
    """Print the QR for url. Colour cells on a terminal; plain text (light-on-dark) when redirected."""
    if not out.isatty():
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4)
        qr.add_data(url)
        qr.print_ascii(out=out, invert=True)
        return
    out.write("\n".join(qr_rows(url)) + "\n")
    out.flush()


def announce(url: str, live: bool = True) -> None:
    bar = "=" * 60
    print(f"\n{bar}\n  Every Child Reads is live at:\n\n  {url}\n\n  Scan with the phone camera:\n", flush=True)
    render_qr(url)
    hint = "" if live else "\n  (Not visible in public DNS yet. If the phone can't open it, wait a minute and rescan.)"
    print(f"\n  {url}{hint}\n{bar}\n", flush=True)


def wait_until_public(url: str, timeout: float = 45) -> bool:
    """Wait until the quick-tunnel hostname resolves in public DNS (True), or give up after timeout.

    cloudflared prints the URL about 5 s before its DNS record exists, and trycloudflare.com has no
    wildcard: a phone that scans too early gets NXDOMAIN, which its resolver may cache for 60 s.
    Asks Cloudflare's own resolver over HTTPS (it serves this zone and does not cache the miss); the
    Mac's system resolver would cache the miss itself.
    """
    host = urllib.parse.urlsplit(url).hostname or ""
    query = "https://1.1.1.1/dns-query?" + urllib.parse.urlencode({"name": host, "type": "A"})
    req = urllib.request.Request(query, headers={"accept": "application/dns-json"})
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                if json.load(r).get("Answer"):
                    return True
        except (OSError, ValueError):
            pass
        time.sleep(1)
    return False


def ignore_stop_signals() -> None:
    """Once shutdown has begun, ignore repeated Ctrl-C / SIGTERM / SIGHUP so cleanup can finish.

    A terminal Ctrl-C or window close signals the whole process group, and `uv run` forwards the
    signal again, so the script receives it twice; the second copy must not interrupt the cleanup."""
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_IGN)


def _stop(*_: object) -> None:
    ignore_stop_signals()  # first signal wins; copies that follow are dropped by the OS
    raise KeyboardInterrupt


def install_stop_handlers() -> None:
    """Ctrl-C, `kill` and closing the Terminal window all start one clean shutdown."""
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _stop)


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def run_tunnel(port: int, verbose: bool) -> int:
    """Run cloudflared until it exits (returns its code). Ctrl-C stops it and re-raises KeyboardInterrupt."""
    exe = shutil.which("cloudflared")
    if not exe:
        print("cloudflared not found. Install it with: brew install cloudflared", file=sys.stderr)
        return 1
    if not port_open(port):
        print(f"Warning: nothing is listening on :{port} yet. Start uvicorn first (README §11).", file=sys.stderr)
    cmd = [exe, "tunnel", "--url", f"http://localhost:{port}"]
    print("$ " + " ".join(cmd), flush=True)
    # Own session so Ctrl-C reaches only the Python side, which then stops cloudflared.
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, start_new_session=True
    )
    url: str | None = None
    connected = False
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if verbose or url is None or PROBLEM_RE.search(line):
                sys.stdout.write(line)
                sys.stdout.flush()
            m = URL_RE.search(line)
            if m and m.group(0) != url:
                url = m.group(0)
                print(f"Tunnel URL {url}: waiting for it to appear in DNS before showing the QR …", flush=True)
                announce(url, live=wait_until_public(url))
            if url and not connected and "Registered tunnel connection" in line:
                connected = True
                print(f"Tunnel connected. {url}", flush=True)
        return proc.wait()
    except KeyboardInterrupt:
        ignore_stop_signals()
        print("\nStopping tunnel…", flush=True)
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000, help="local port uvicorn listens on (default 8000)")
    ap.add_argument("--verbose", action="store_true", help="keep showing all cloudflared log lines")
    ap.add_argument("--show", metavar="URL", help="only print a QR code for URL (no tunnel)")
    args = ap.parse_args()
    install_stop_handlers()
    if args.show:
        announce(args.show)
        return
    try:
        sys.exit(run_tunnel(args.port, args.verbose))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
