#!/bin/bash
# Double-click in Finder to start Every Child Reads for the demo: app server + Cloudflare tunnel + QR code.
# Same as running:  cd backend && uv run python ../scripts/demo.py
# Stop with Ctrl-C, or just close this window. Extra arguments are passed on (e.g. --no-tunnel).
cd "$(dirname "$0")/backend" || exit 1
# Finder-launched shells may miss Homebrew / uv on PATH
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "uv not found. Install it with: brew install uv"
  read -r -p "Press Enter to close this window…"
  exit 1
fi
uv run python ../scripts/demo.py "$@"
status=$?
echo
read -r -p "Demo stopped (exit $status). Press Enter to close this window…"
