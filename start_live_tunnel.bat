@echo off
title Voice Studio - LIVE PUBLIC TUNNEL (Cloudflare)
cd /d "%~dp0"

if not exist ".venv\Scripts\cloudflared.exe" (
    echo [INFO] Mengunduh cloudflared.exe...
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile '.venv\Scripts\cloudflared.exe'"
)

echo ============================================================
echo   VOICE STUDIO - LIVE PUBLIC LINK (CLOUDFLARE TUNNEL)
echo   Pastikan server lokal Voice Studio (port 7860) sedang jalan!
echo   Salin link https://xxxx.trycloudflare.com yang muncul di bawah.
echo ============================================================
echo.
".venv\Scripts\cloudflared.exe" tunnel --url http://127.0.0.1:7860
pause
