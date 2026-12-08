@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Financial Tracker

where py >nul 2>nul
if %errorlevel%==0 (set PY=py) else (set PY=python)

if not exist ".venv\Scripts\python.exe" (
  echo Menyiapkan lingkungan Python ^(hanya sekali^)...
  %PY% -m venv .venv
  if errorlevel 1 goto gagal
)
call ".venv\Scripts\activate.bat"
python -m pip install -q -r requirements.txt
if errorlevel 1 goto gagal

start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5000"
python app.py
goto selesai

:gagal
echo.
echo Gagal menyiapkan aplikasi. Pastikan Python 3.9 atau lebih baru sudah terpasang
echo ^(unduh di python.org, centang "Add python.exe to PATH"^) dan internet aktif
echo untuk instalasi pertama.
:selesai
pause
