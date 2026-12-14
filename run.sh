#!/usr/bin/env sh
# Start Chess Alien on macOS / Linux.  First time:  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd "$(dirname "$0")" || exit 1
if [ -x ".venv/bin/python" ]; then exec .venv/bin/python -m alienbot; else exec python3 -m alienbot; fi
