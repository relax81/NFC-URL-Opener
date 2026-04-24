import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import webbrowser
import subprocess
import os
from datetime import datetime

try:
    from smartcard.System import readers
    from smartcard.util import toHexString
    from smartcard.CardMonitoring import CardMonitor, CardObserver
    PYSCARD_AVAILABLE = True
except ImportError:
    PYSCARD_AVAILABLE = False
    CardObserver = object  # dummy so _CardHandler class definition doesn't crash

# NDEF URI prefix table (NFC Forum URI RTD spec)
URI_PREFIXES = {
    0x00: "",
    0x01: "http://www.",
    0x02: "https://www.",
    0x03: "http://",
    0x04: "https://",
    0x05: "tel:",
    0x06: "mailto:",
    0x07: "ftp://anonymous:anonymous@",
    0x08: "ftp://ftp.",
    0x09: "ftps://",
    0x0A: "sftp://",
    0x0B: "smb://",
    0x0C: "nfs://",
    0x0D: "ftp://",
    0x0E: "dav://",
    0x0F: "news:",
    0x10: "telnet://",
    0x11: "imap:",
    0x12: "rtsp://",
    0x13: "urn:",
    0x14: "pop:",
    0x15: "sip:",
    0x16: "sips:",
    0x17: "tftp:",
    0x18: "btspp://",
    0x19: "btl2cap://",
    0x1A: "btgoep://",
    0x1B: "tcpobex://",
    0x1C: "irdaobex://",
    0x1D: "file://",
    0x1E: "urn:epc:id:",
    0x1F: "urn:epc:tag:",
    0x20: "urn:epc:pat:",
    0x21: "urn:epc:raw:",
    0x22: "urn:epc:",
    0x23: "urn:nfc:",
}


def parse_ndef_url(data):
    """Walk NTAG TLV structure and return first URI record payload."""
    i = 0
    while i < len(data):
        tlv_type = data[i]
        i += 1
        if tlv_type == 0xFE:  # Terminator
            break
        if tlv_type == 0x00:  # Null padding
            continue
        if i >= len(data):
            break
        # Read length (supports 3-byte extended length)
        length = data[i]
        i += 1
        if length == 0xFF:
            if i + 1 >= len(data):
                break
            length = (data[i] << 8) | data[i + 1]
            i += 2
        if tlv_type == 0x03:  # NDEF Message TLV
            return _parse_ndef_records(data[i: i + length])
        i += length  # skip unknown TLV value
    return None


def _parse_ndef_records(data):
    """Parse NDEF records and return the first URI string found."""
    i = 0
    while i < len(data):
        if i >= len(data):
            break
        header = data[i]
        i += 1
        tnf        = header & 0x07
        il         = (header >> 3) & 0x01
        sr         = (header >> 4) & 0x01

        if i >= len(data):
            break
        type_len = data[i];  i += 1

        if sr:
            if i >= len(data): break
            payload_len = data[i];  i += 1
        else:
            if i + 3 >= len(data): break
            payload_len = (data[i] << 24) | (data[i+1] << 16) | (data[i+2] << 8) | data[i+3]
            i += 4

        id_len = 0
        if il:
            if i >= len(data): break
            id_len = data[i];  i += 1

        if i + type_len > len(data): break
        rec_type = data[i: i + type_len]
        i += type_len + id_len  # skip type + optional ID

        if i + payload_len > len(data): break
        payload = data[i: i + payload_len]
        i += payload_len

        # Well-Known URI record (TNF=1, Type='U' = 0x55)
        if tnf == 0x01 and rec_type == [0x55] and payload:
            prefix = URI_PREFIXES.get(payload[0], "")
            uri = prefix + bytes(payload[1:]).decode("utf-8", errors="replace")
            return uri

        # Well-Known Text record — return text if it looks like a URL
        if tnf == 0x01 and rec_type == [0x54] and payload:
            lang_len = payload[0] & 0x3F
            text = bytes(payload[1 + lang_len:]).decode("utf-8", errors="replace")
            if text.startswith(("http://", "https://", "ftp://")):
                return text

    return None


class _CardHandler(CardObserver):
    """Receives card-insert / card-remove events from pyscard CardMonitor."""
    def __init__(self, app):
        self._app = app

    def update(self, observable, actions):
        added, removed = actions
        for card in added:
            threading.Thread(target=self._app._on_card_added, args=(card,), daemon=True).start()
        for _ in removed:
            self._app.root.after(0, self._app._on_card_removed)


class NFCURLOpener:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NFC URL Opener")
        self.root.geometry("540x420")
        self.root.resizable(True, True)
        self.root.minsize(420, 340)

        self._monitor = None
        self._handler = None
        self._browsers = self._detect_browsers()  # {display_name: path_or_None}

        self._build_ui()

        if not PYSCARD_AVAILABLE:
            self._log(
                "FEHLER: pyscard nicht installiert.\n"
                "  Bitte führe im Terminal aus:  pip install pyscard",
                "error",
            )
        else:
            self._log("NFC URL Opener bereit — klicke 'Starten'.", "info")

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=10)
        main.grid(sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        # --- Status bar ---
        sf = ttk.LabelFrame(main, text="Status", padding=6)
        sf.grid(row=0, sticky="ew", pady=(0, 6))
        sf.columnconfigure(1, weight=1)

        self._dot_canvas = tk.Canvas(sf, width=20, height=20, highlightthickness=0)
        self._dot_canvas.grid(row=0, column=0, padx=(0, 8))
        self._dot = self._dot_canvas.create_oval(3, 3, 17, 17, fill="#888888", outline="")

        self._status_lbl  = ttk.Label(sf, text="Inaktiv", font=("Segoe UI", 10))
        self._status_lbl.grid(row=0, column=1, sticky="w")

        self._reader_lbl = ttk.Label(sf, text="", font=("Segoe UI", 8), foreground="#555555")
        self._reader_lbl.grid(row=1, column=0, columnspan=2, sticky="w")

        # --- Buttons ---
        bf = ttk.Frame(main)
        bf.grid(row=1, sticky="ew", pady=(0, 6))

        self._btn_start = ttk.Button(bf, text="▶  Starten",  command=self.start, width=14)
        self._btn_start.grid(row=0, column=0, padx=(0, 4))

        self._btn_stop  = ttk.Button(bf, text="■  Stoppen", command=self.stop,  width=14, state="disabled")
        self._btn_stop.grid(row=0, column=1, padx=(0, 4))

        ttk.Button(bf, text="Log leeren", command=self._clear_log, width=12).grid(row=0, column=2)

        # --- Browser selector ---
        bsf = ttk.LabelFrame(main, text="Browser", padding=6)
        bsf.grid(row=2, sticky="ew", pady=(0, 6))
        bsf.columnconfigure(1, weight=1)

        self._browser_var = tk.StringVar()
        browser_names = list(self._browsers.keys())
        self._browser_combo = ttk.Combobox(
            bsf, textvariable=self._browser_var,
            values=browser_names, state="readonly", width=30
        )
        self._browser_combo.grid(row=0, column=0, sticky="w")
        self._browser_combo.set(browser_names[0])

        self._browser_hint = ttk.Label(bsf, text="", font=("Segoe UI", 8), foreground="#555555")
        self._browser_hint.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self._browser_combo.bind("<<ComboboxSelected>>", self._on_browser_changed)
        self._on_browser_changed()  # set initial hint

        # --- Log ---
        lf = ttk.LabelFrame(main, text="Scan-Protokoll", padding=5)
        lf.grid(row=3, sticky="nsew")
        lf.columnconfigure(0, weight=1)
        lf.rowconfigure(0, weight=1)

        self._log_box = scrolledtext.ScrolledText(
            lf, height=12, font=("Consolas", 9), state="disabled", wrap="word"
        )
        self._log_box.grid(sticky="nsew")
        self._log_box.tag_configure("info",    foreground="#111111")
        self._log_box.tag_configure("success", foreground="#006600")
        self._log_box.tag_configure("warning", foreground="#885500")
        self._log_box.tag_configure("error",   foreground="#aa0000")

    def _log(self, message: str, level: str = "info"):
        ts = datetime.now().strftime("%H:%M:%S")
        self._log_box.config(state="normal")
        self._log_box.insert("end", f"[{ts}] {message}\n", level)
        self._log_box.see("end")
        self._log_box.config(state="disabled")

    def _clear_log(self):
        self._log_box.config(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.config(state="disabled")

    def _set_status(self, text: str, color: str):
        self._dot_canvas.itemconfig(self._dot, fill=color)
        self._status_lbl.config(text=text)

    def _on_browser_changed(self, _event=None):
        name = self._browser_var.get()
        path = self._browsers.get(name)
        if path is None:
            hint = "Öffnet mit dem Windows-Standardbrowser"
        elif "firefox" in path.lower():
            hint = "Öffnet in einem neuen Tab"
        else:
            hint = "Öffnet immer in einem neuen Tab"
        self._browser_hint.config(text=hint)

    @staticmethod
    def _detect_browsers() -> dict:
        candidates = {
            "Standard-Browser (Windows)": None,
            "Firefox": [
                r"C:\Program Files\Mozilla Firefox\firefox.exe",
                r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
            ],
            "Google Chrome": [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ],
            "Microsoft Edge": [
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            ],
            "Brave": [
                r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
            ],
        }
        found = {"Standard-Browser (Windows)": None}
        for name, paths in candidates.items():
            if paths is None:
                continue
            for path in paths:
                if os.path.exists(path):
                    found[name] = path
                    break
        return found

    # --------------------------------------------------------- control -------

    def start(self):
        if not PYSCARD_AVAILABLE:
            self._log("pyscard fehlt — Installation notwendig.", "error")
            return

        # Check that at least one reader is present before starting
        try:
            available = readers()
        except Exception as e:
            self._log(f"Reader-Fehler: {e}", "error")
            return

        if not available:
            self._log("Kein NFC-Reader gefunden! Reader anschließen und erneut versuchen.", "error")
            self._set_status("Kein NFC-Reader gefunden!", "#cc0000")
            return

        reader_name = str(available[0])
        self._reader_lbl.config(text=f"Reader: {reader_name}")

        self._handler = _CardHandler(self)
        self._monitor = CardMonitor()
        self._monitor.addObserver(self._handler)

        self._btn_start.config(state="disabled")
        self._btn_stop.config(state="normal")
        self._set_status("Aktiv — warte auf NFC-Tag …", "#009900")
        self._log("Scanner gestartet.", "info")

    def stop(self):
        if self._monitor and self._handler:
            try:
                self._monitor.deleteObserver(self._handler)
            except Exception:
                pass
        self._monitor = None
        self._handler = None

        self._btn_start.config(state="normal")
        self._btn_stop.config(state="disabled")
        self._set_status("Inaktiv", "#888888")
        self._reader_lbl.config(text="")
        self._log("Scanner gestoppt.", "info")

    # ------------------------------------------------- card event handlers ---

    def _on_card_added(self, card):
        """Called in a worker thread when a tag is placed on the reader."""
        try:
            conn = card.createConnection()
            conn.connect()

            data, sw1, sw2 = conn.transmit([0xFF, 0xCA, 0x00, 0x00, 0x00])
            if sw1 == 0x90 and sw2 == 0x00:
                uid_str = toHexString(data)
                self.root.after(0, lambda: self._log(f"Tag erkannt: UID = {uid_str}", "info"))
                self.root.after(0, lambda: self._set_status("Tag liegt auf …", "#0055cc"))

                url = self._read_ndef_url(conn)
                if url:
                    self.root.after(0, lambda u=url: self._log(f"URL: {u}", "success"))
                    self.root.after(0, lambda u=url: self._open_url(u))
                else:
                    self.root.after(0, lambda: self._log("Keine URL auf diesem Tag gefunden.", "warning"))

            conn.disconnect()
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(f"Lesefehler: {e}", "error"))

    def _on_card_removed(self):
        """Called on the tkinter main thread when the tag is removed."""
        self._log("Tag entfernt.", "info")
        self._set_status("Aktiv — warte auf NFC-Tag …", "#009900")

    def _read_ndef_url(self, conn) -> str | None:
        """Read pages from NTAG starting at page 4 and parse NDEF."""
        raw = []
        try:
            for start_page in range(4, 45, 4):
                # READ BINARY: FF B0 00 <page> <16 bytes = 4 pages>
                resp, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, start_page, 0x10])
                if sw1 == 0x90 and sw2 == 0x00:
                    raw.extend(resp)
                    if 0xFE in resp:  # terminator TLV found
                        break
                else:
                    break
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(f"NDEF-Lesefehler: {e}", "warning"))
            return None

        return parse_ndef_url(raw) if raw else None

    def _open_url(self, url: str):
        try:
            path = self._browsers.get(self._browser_var.get())
            if path is None:
                webbrowser.open(url)
            else:
                subprocess.Popen([path, url])
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(f"Browser-Fehler: {e}", "error"))


def main():
    root = tk.Tk()
    app  = NFCURLOpener(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.stop(), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()
