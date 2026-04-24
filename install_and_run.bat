@echo off
title NFC URL Opener – Setup & Start
echo ============================================
echo  NFC URL Opener – Einrichtung und Start
echo ============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Python ist nicht installiert oder nicht im PATH.
    echo Bitte Python von https://www.python.org/downloads/ installieren.
    echo Beim Installieren "Add Python to PATH" aktivieren!
    pause
    exit /b 1
)

echo Python gefunden:
python --version
echo.

:: Install pyscard
echo Installiere Abhaengigkeiten ...
pip install pyscard --quiet
if errorlevel 1 (
    echo FEHLER: Installation von pyscard fehlgeschlagen.
    echo Versuche: pip install pyscard
    pause
    exit /b 1
)

echo Abhaengigkeiten installiert.
echo.
echo Starte NFC URL Opener ...
echo.

start "" pythonw "%~dp0nfc_url_opener.py"
