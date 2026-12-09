@echo off
echo Starting Vocational Timetable Backend (FastAPI + OR-Tools)...
start "Timetable Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"

echo Starting Vocational Timetable Frontend (React + Vite)...
start "Timetable Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo Open http://localhost:5173 in your browser.
