@echo off
rem Windows: sets everything up the first time, then starts the app.
cd /d "%~dp0backend"
if not exist .venv python -m venv .venv || goto :error
.venv\Scripts\python -m pip install -q -r requirements.txt || goto :error
echo Open http://localhost:8000 once you see "Application startup complete". Press Ctrl+C to stop.
.venv\Scripts\python -m uvicorn app.main:app --port 8000
goto :eof
:error
echo Setup failed. Is Python 3.11 or newer installed and on PATH?
pause
