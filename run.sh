#!/usr/bin/env bash
# Mac / Linux: sets everything up the first time, then starts the app.
set -e
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
echo "Open http://localhost:8000 once you see 'Application startup complete'. Press Ctrl+C to stop."
.venv/bin/python -m uvicorn app.main:app --port 8000
