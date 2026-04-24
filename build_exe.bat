@echo off
title NFC URL Opener – EXE Build
echo ============================================
echo  NFC URL Opener – EXE erstellen
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Python nicht gefunden.
    pause & exit /b 1
)

echo Installiere Abhaengigkeiten ...
pip install pyscard pyinstaller --quiet
if errorlevel 1 (
    echo FEHLER: Installation fehlgeschlagen.
    pause & exit /b 1
)

echo.
echo Baue EXE (dauert ca. 30-60 Sekunden) ...
echo.

pyinstaller ^
    --onefile ^
    --windowed ^
    --name "NFC URL Opener" ^
    --hidden-import smartcard.scard ^
    --hidden-import smartcard.System ^
    --hidden-import smartcard.Exceptions ^
    "%~dp0nfc_url_opener.py"

if errorlevel 1 (
    echo.
    echo FEHLER: Build fehlgeschlagen. Siehe Ausgabe oben.
    pause & exit /b 1
)

echo.
echo ============================================
echo  Fertig!
echo  EXE liegt in: %~dp0dist\NFC URL Opener.exe
echo ============================================
echo.

:: Kopiere EXE direkt in den Projektordner
copy "%~dp0dist\NFC URL Opener.exe" "%~dp0NFC URL Opener.exe" >nul
echo EXE wurde auch hierher kopiert: %~dp0NFC URL Opener.exe
echo.
pause
