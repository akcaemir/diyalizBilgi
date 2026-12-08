@echo off
title Hemodiyaliz Unitesi - Ilk Kurulum
chcp 65001 >nul
cd /d "%~dp0"

echo Python sanal ortami (.venv) hazirlaniyor...
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if %errorlevel% equ 0 (
        py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo [HATA] Sanal ortam olusturulamadi. Python 3 kurulu mu?
    pause
    exit /b 1
)

echo Gerekli paketler yukleniyor (requirements.txt)...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [HATA] Paketler yuklenemedi.
    pause
    exit /b 1
)

echo.
echo Kurulum tamamlandi. Sunucuyu BASLAT.bat ile baslatabilirsiniz.
echo Hic kullanici yoksa once: .venv\Scripts\python.exe araclar\admin_olustur.py
pause
