@echo off
set "DATABASE_URL=postgresql://neondb_owner:npg_ZoiLIg8eWCJ2@ep-green-heart-bih1m4l0-pooler.c-5.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
set "CORS_ORIGINS=*"

echo Starting Backend...
start "Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\uvicorn.exe app.main:app --port 8000"

timeout /t 8 >nul

echo Starting Tunnel...
start "Tunnel" cmd /k "cloudflared tunnel --url http://localhost:8000"

echo.
echo Copy the https://....trycloudflare.com link from the Tunnel window
echo and paste it in the Settings page of the website.