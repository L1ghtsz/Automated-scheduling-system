@echo off
rem Allow other computers (same Wi-Fi) to call this backend
set "CORS_ORIGINS=*"

echo Starting Backend (LAN mode)...
start "Timetable Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000"

echo Starting Frontend (LAN mode)...
start "Timetable Frontend" cmd /k "cd /d %~dp0frontend && npm run dev -- --host"

echo.
echo ===== IP address of this computer =====
ipconfig | findstr /C:"IPv4"
echo.
echo On OTHER computers (same Wi-Fi), open:
echo     http://YOUR-IP:5173
echo Then go to Settings and set Backend URL to:
echo     http://YOUR-IP:8000
echo.
pause