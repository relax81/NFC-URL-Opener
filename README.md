# NFC URL Opener

A lightweight Windows desktop app that automatically opens URLs from NFC tags in your browser — just tap and go.

## Overview

NFC URL Opener listens for NTAG-based NFC cards placed on an ACR122U reader, reads the NDEF URL record, and immediately opens it in the browser of your choice. No configuration needed beyond starting the scanner.

![NFC URL Opener screenshot](screenshots/screenshot_2.png)

## Features

- **Auto-open URLs** — detects NDEF URI and Text records, resolves all standard NFC Forum URI prefixes
- **Erase tag** — overwrites the NDEF content of the currently placed tag with an empty record (one click)
- **Browser selector** — auto-detects installed browsers (Chrome, Firefox, Edge, Brave) or uses the Windows default
- **Bilingual UI** — English and German, auto-detected from the system locale at startup
- **Scan log** — timestamped, color-coded event log with tag UID display
- **Status indicator** — color-coded dot shows idle / active / tag-present states
- **Standalone EXE** — no Python required on the target machine when using the pre-built binary

## Requirements

### Running from source

- Windows 10 / 11
- Python 3.10+
- [pyscard](https://pyscard.sourceforge.io/) (`pip install pyscard`)
- ACR122U NFC reader (or compatible PC/SC reader)

### Running the pre-built EXE

- Windows 10 / 11
- ACR122U NFC reader with its PC/SC driver installed

## Installation & Usage

### Option A — Quick start (Python)

1. Connect the ACR122U reader.
2. Double-click **`install_and_run.bat`**.  
   The script installs `pyscard` and launches the app automatically.

### Option B — Pre-built EXE

Download **`NFC URL Opener.exe`** from the [Releases](../../releases) page and run it directly — no Python needed.

### Option C — Run manually

```bash
pip install pyscard
python nfc_url_opener.py
```

## Build from Source

To produce a standalone `.exe` yourself:

```bash
# or just double-click build_exe.bat
pip install pyscard pyinstaller
pyinstaller --onefile --windowed --name "NFC URL Opener" \
    --hidden-import smartcard.scard \
    --hidden-import smartcard.System \
    --hidden-import smartcard.Exceptions \
    nfc_url_opener.py
```

The finished binary is placed in `dist/NFC URL Opener.exe` and copied to the project root.

## How It Works

1. The app registers a PC/SC card observer via `pyscard`.
2. When a tag is detected, it reads the NDEF data block by block (pages 4–44).
3. The TLV container is parsed to find NDEF message type `0x03`.
4. URI records (`U` type, TNF 0x01) have their prefix byte resolved against the full NFC Forum URI prefix table.
5. Text records (`T` type) that contain a URL are also recognized.
6. The resolved URL is opened in the selected browser via `webbrowser.open` (default) or `subprocess.Popen` (specific browser).

## Supported NFC Tag Types

- **NTAG213 / NTAG215 / NTAG216** (most common passive NFC stickers)
- Any ISO 14443-A tag readable by the ACR122U that stores NDEF URI or Text records

## Project Structure

```
nfc_url_opener.py   — main application (single file)
requirements.txt    — Python dependencies
install_and_run.bat — one-click setup and launch
build_exe.bat       — builds standalone EXE with PyInstaller
```

## License

MIT

---

*Vibe coded with [Claude Code](https://claude.ai/code)* ✨
