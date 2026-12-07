@echo off
title Voice Studio - Unlimited Local TTS (Qwen3-TTS)
cd /d "%~dp0"

echo ============================================================
echo   VOICE STUDIO - UNLIMITED LOCAL TTS & VOICE CLONING
echo ============================================================
echo.

REM 1. Cari Python 3.12 / 3.11 / 3.10 yang asli (bukan stub Windows Store)
set "PY_EXE="
for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
) do (
    if exist %%~P (
        set "PY_EXE=%%~P"
        goto :found_python
    )
)

echo [INFO] Python 3.12 belum terpasang. Menginstal Python 3.12 via winget...
winget install -e --id Python.Python.3.12 --source winget --accept-package-agreements --accept-source-agreements
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    goto :found_python
)

echo [ERROR] Python 3.12 belum ditemukan otomatis. Tutup jendela ini lalu jalankan ulang setelah instalasi selesai.
pause
exit /b 1

:found_python
echo [OK] Menggunakan Python: %PY_EXE%

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Membuat virtual environment (.venv)...
    "%PY_EXE%" -m venv .venv
)

if not exist ".venv\.deps_installed" (
    echo [INFO] Menginstal PyTorch CUDA 12.4 + Qwen3-TTS + FastAPI...
    echo        (Hanya sekali di awal, membutuhkan koneksi internet)
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\pip.exe" install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
    ".venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Instalasi dependensi gagal. Cek koneksi internet lalu coba jalankan ulang.
        pause
        exit /b 1
    )
    echo done > ".venv\.deps_installed"
)

echo.
echo [SIAP] Membuka Voice Studio di http://127.0.0.1:7860
echo        (Biarkan jendela hitam ini tetap terbuka selama digunakan)
echo.
start "" "http://127.0.0.1:7860"
".venv\Scripts\python.exe" app.py
pause
