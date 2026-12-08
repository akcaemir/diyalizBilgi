@echo off
title Hemodiyaliz Sunucusu
chcp 65001 >nul
cd /d "%~dp0"
:: Gelistirme icin: sunucuyu bu pencerede calistirir (hatalar burada gorunur).
:: Ilk kez: KURULUM.bat
if not exist ".venv\Scripts\python.exe" (
    echo Once KURULUM.bat calistirin.
    pause
    exit /b 1
)
start "" http://localhost:5000/yonetim/
".venv\Scripts\python.exe" app.py
pause
