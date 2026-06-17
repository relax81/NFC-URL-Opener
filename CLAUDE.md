# CLAUDE.md

Hinweise für Claude Code zu diesem Projekt.

## Projekt

**NFC URL Opener** — schlanke Windows-Desktop-App (Python/Tkinter), die URLs von
NFC-Tags (NTAG via ACR122U / PC-SC) ausliest und im gewählten Browser öffnet.

Der gesamte Code liegt in einer Datei: `nfc_url_opener.py`.

## Struktur

```
nfc_url_opener.py   — Hauptanwendung (Single File)
requirements.txt    — Python-Abhängigkeiten (pyscard)
install_and_run.bat — One-Click Setup + Start
build_exe.bat       — baut Standalone-EXE via PyInstaller
```

## Build

```bash
pip install pyscard pyinstaller
# oder einfach build_exe.bat doppelklicken
```
Ergebnis: `dist/NFC URL Opener.exe` (wird zusätzlich ins Projekt-Root kopiert).

## Git / Auth

- Remote: `https://github.com/relax81/NFC-URL-Opener.git` (token-frei).
- Authentifizierung läuft über den **Windows Git Credential Manager**
  (`credential.helper = manager`) — kein PAT in der Remote-URL.
