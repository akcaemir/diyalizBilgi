@echo off
chcp 65001 >nul
cd /d "%~dp0"
:: Iki ayri exe uretir: DAGITIM\DiyalizSunucu\DiyalizSunucu.exe ve DAGITIM\DiyalizTV\DiyalizTV.exe
:: Gerekli: SUNUCU\.venv (KURULUM.bat) + pip install pyinstaller
set "PY=%~dp0SUNUCU\.venv\Scripts\python.exe"
set "OUT=%~dp0DAGITIM"
set "WORK=%~dp0build"

pushd SUNUCU
"%PY%" -m PyInstaller --noconfirm --onefile --name DiyalizSunucu --distpath "%OUT%\DiyalizSunucu" --workpath "%WORK%" --specpath "%WORK%" ^
  --add-data "%CD%\yonetim\templates;yonetim\templates" --add-data "%CD%\yonetim\static;yonetim\static" ^
  app.py || goto hata
:: Veri dosyalari: sadece yoksa kopyala (canli veriyi ezme)
for %%F in (diyaliz_veritabani.sqlite silinen_hastalar.sqlite .env) do (
  if not exist "%OUT%\DiyalizSunucu\%%F" if exist "%%F" copy "%%F" "%OUT%\DiyalizSunucu\" >nul
)
popd

pushd TV
"%PY%" -m PyInstaller --noconfirm --onefile --name DiyalizTV --distpath "%OUT%\DiyalizTV" --workpath "%WORK%" --specpath "%WORK%" ^
  --add-data "%CD%\web;web" tv.py || goto hata
popd
rmdir /s /q "%WORK%"

echo.
echo TAMAM. Sunucu bilgisayarina: DAGITIM\DiyalizSunucu klasoru
echo        TV bilgisayarina      : DAGITIM\DiyalizTV klasoru
pause
exit /b 0

:hata
popd
echo DERLEME HATASI
pause
exit /b 1
