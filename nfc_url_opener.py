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

TRANSLATIONS = {
    "de": {
        "status_frame":        "Status",
        "status_inactive":     "Inaktiv",
        "status_waiting":      "Aktiv — warte auf NFC-Tag …",
        "status_on_reader":    "Tag liegt auf …",
        "status_no_reader":    "Kein NFC-Reader gefunden!",
        "btn_start":           "▶  Starten",
        "btn_stop":            "■  Stoppen",
        "btn_clear":           "Log leeren",
        "btn_erase":           "Tag löschen",
        "browser_frame":       "Browser",
        "browser_default":     "Standard-Browser (Windows)",
        "hint_default":        "Öffnet mit dem Windows-Standardbrowser",
        "hint_new_tab":        "Öffnet in einem neuen Tab",
        "log_frame":           "Scan-Protokoll",
        "lang_label":          "Sprache:",
        "reader_prefix":       "Reader: ",
        "msg_ready":           "NFC URL Opener bereit — klicke ‘Starten’.",
        "msg_no_pyscard":      "FEHLER: pyscard nicht installiert.\n  Bitte ausführen:  pip install pyscard",
        "msg_no_pyscard_btn":  "pyscard fehlt — Installation notwendig.",
        "msg_started":         "Scanner gestartet.",
        "msg_stopped":         "Scanner gestoppt.",
        "msg_no_reader_log":   "Kein NFC-Reader gefunden! Reader anschließen und erneut versuchen.",
        "msg_tag_uid":         "Tag erkannt: UID = {uid}",
        "msg_url":             "URL: {url}",
        "msg_no_url":          "Keine URL auf diesem Tag gefunden.",
        "msg_tag_removed":     "Tag entfernt.",
        "msg_read_err":        "Lesefehler: {e}",
        "msg_ndef_err":        "NDEF-Lesefehler: {e}",
        "msg_browser_err":     "Browser-Fehler: {e}",
        "msg_reader_err":      "Reader-Fehler: {e}",
        "msg_erase_ok":        "Tag erfolgreich gelöscht.",
        "msg_erase_err":       "Löschfehler: {e}",
        "msg_erase_no_tag":    "Kein Tag auf dem Reader.",
    },
    "en": {
        "status_frame":        "Status",
        "status_inactive":     "Inactive",
        "status_waiting":      "Active — waiting for NFC tag …",
        "status_on_reader":    "Tag on reader …",
        "status_no_reader":    "No NFC reader found!",
        "btn_start":           "▶  Start",
        "btn_stop":            "■  Stop",
        "btn_clear":           "Clear log",
        "btn_erase":           "Erase tag",
        "browser_frame":       "Browser",
        "browser_default":     "Default browser (Windows)",
        "hint_default":        "Opens with the Windows default browser",
        "hint_new_tab":        "Opens in a new tab",
        "log_frame":           "Scan log",
        "lang_label":          "Language:",
        "reader_prefix":       "Reader: ",
        "msg_ready":           "NFC URL Opener ready — click ‘Start’.",
        "msg_no_pyscard":      "ERROR: pyscard not installed.\n  Please run:  pip install pyscard",
        "msg_no_pyscard_btn":  "pyscard missing — installation required.",
        "msg_started":         "Scanner started.",
        "msg_stopped":         "Scanner stopped.",
        "msg_no_reader_log":   "No NFC reader found! Connect reader and try again.",
        "msg_tag_uid":         "Tag detected: UID = {uid}",
        "msg_url":             "URL: {url}",
        "msg_no_url":          "No URL found on this tag.",
        "msg_tag_removed":     "Tag removed.",
        "msg_read_err":        "Read error: {e}",
        "msg_ndef_err":        "NDEF read error: {e}",
        "msg_browser_err":     "Browser error: {e}",
        "msg_reader_err":      "Reader error: {e}",
        "msg_erase_ok":        "Tag erased successfully.",
        "msg_erase_err":       "Erase error: {e}",
        "msg_erase_no_tag":    "No tag on the reader.",
    },
}

LANG_OPTIONS = {"Deutsch": "de", "English": "en"}
BROWSER_DEFAULT = "__default__"
VERSION = "1.1.0"


def _detect_system_lang() -> str:
    try:
        import locale
        code = locale.windows_locale.get(locale.getdefaultlocale()[0] or "", "")
        return "de" if code.startswith("de") else "en"
    except Exception:
        return "en"


def parse_ndef_url(data):
    i = 0
    while i < len(data):
        tlv_type = data[i]
        i += 1
        if tlv_type == 0xFE:
            break
        if tlv_type == 0x00:
            continue
        if i >= len(data):
            break
        length = data[i]
        i += 1
        if length == 0xFF:
            if i + 1 >= len(data):
                break
            length = (data[i] << 8) | data[i + 1]
            i += 2
        if tlv_type == 0x03:
            return _parse_ndef_records(data[i: i + length])
        i += length
    return None


def _parse_ndef_records(data):
    i = 0
    while i < len(data):
        if i >= len(data):
            break
        header = data[i];  i += 1
        tnf = header & 0x07
        il  = (header >> 3) & 0x01
        sr  = (header >> 4) & 0x01

        if i >= len(data): break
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
        i += type_len + id_len

        if i + payload_len > len(data): break
        payload = data[i: i + payload_len]
        i += payload_len

        if tnf == 0x01 and rec_type == [0x55] and payload:
            prefix = URI_PREFIXES.get(payload[0], "")
            return prefix + bytes(payload[1:]).decode("utf-8", errors="replace")

        if tnf == 0x01 and rec_type == [0x54] and payload:
            lang_len = payload[0] & 0x3F
            text = bytes(payload[1 + lang_len:]).decode("utf-8", errors="replace")
            if text.startswith(("http://", "https://", "ftp://")):
                return text

    return None


class _CardHandler(CardObserver):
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
        self.root.title(f"NFC URL Opener v{VERSION}")
        self.root.geometry("560x460")
        self.root.resizable(True, True)
        self.root.minsize(430, 370)

        self._lang         = _detect_system_lang()
        self._monitor      = None
        self._handler      = None
        self._current_card = None
        self._browsers     = self._detect_browsers()

        self._build_ui()

        if not PYSCARD_AVAILABLE:
            self._log(self._t("msg_no_pyscard"), "error")
        else:
            self._log(self._t("msg_ready"), "info")

    # ---------------------------------------------------------------- i18n --

    def _t(self, key: str, **kwargs) -> str:
        text = TRANSLATIONS.get(self._lang, TRANSLATIONS["de"]).get(key, key)
        return text.format(**kwargs) if kwargs else text

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        main = ttk.Frame(self.root, padding=10)
        main.grid(sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(4, weight=1)

        # --- Status ---
        self._sf = ttk.LabelFrame(main, text=self._t("status_frame"), padding=6)
        self._sf.grid(row=0, sticky="ew", pady=(0, 6))
        self._sf.columnconfigure(1, weight=1)

        self._dot_canvas = tk.Canvas(self._sf, width=20, height=20, highlightthickness=0)
        self._dot_canvas.grid(row=0, column=0, padx=(0, 8))
        self._dot = self._dot_canvas.create_oval(3, 3, 17, 17, fill="#888888", outline="")

        self._status_lbl = ttk.Label(self._sf, text=self._t("status_inactive"), font=("Segoe UI", 10))
        self._status_lbl.grid(row=0, column=1, sticky="w")

        self._reader_lbl = ttk.Label(self._sf, text="", font=("Segoe UI", 8), foreground="#555555")
        self._reader_lbl.grid(row=1, column=0, columnspan=2, sticky="w")

        # --- Buttons + language ---
        bf = ttk.Frame(main)
        bf.grid(row=1, sticky="ew", pady=(0, 6))
        bf.columnconfigure(4, weight=1)

        self._btn_start = ttk.Button(bf, text=self._t("btn_start"), command=self.start, width=14)
        self._btn_start.grid(row=0, column=0, padx=(0, 4))

        self._btn_stop = ttk.Button(bf, text=self._t("btn_stop"), command=self.stop, width=14, state="disabled")
        self._btn_stop.grid(row=0, column=1, padx=(0, 4))

        self._btn_clear = ttk.Button(bf, text=self._t("btn_clear"), command=self._clear_log, width=12)
        self._btn_clear.grid(row=0, column=2, padx=(0, 4))

        self._btn_erase = ttk.Button(bf, text=self._t("btn_erase"), command=self._erase_tag, width=14, state="disabled")
        self._btn_erase.grid(row=0, column=3)

        # Language selector — right-aligned in the button row
        self._lang_label = ttk.Label(bf, text=self._t("lang_label"), font=("Segoe UI", 8))
        self._lang_label.grid(row=0, column=5, padx=(8, 4))

        default_lang_label = next(k for k, v in LANG_OPTIONS.items() if v == self._lang)
        self._lang_var = tk.StringVar(value=default_lang_label)
        lang_combo = ttk.Combobox(
            bf, textvariable=self._lang_var,
            values=list(LANG_OPTIONS.keys()), state="readonly", width=9
        )
        lang_combo.grid(row=0, column=6)
        lang_combo.bind("<<ComboboxSelected>>", self._on_lang_changed)

        # --- Browser selector ---
        self._bsf = ttk.LabelFrame(main, text=self._t("browser_frame"), padding=6)
        self._bsf.grid(row=2, sticky="ew", pady=(0, 6))
        self._bsf.columnconfigure(1, weight=1)

        self._browser_idx = 0  # selection stored as index, survives language change
        self._browser_combo = ttk.Combobox(
            self._bsf, values=self._browser_display_names(),
            state="readonly", width=30
        )
        self._browser_combo.grid(row=0, column=0, sticky="w")
        self._browser_combo.current(0)

        self._browser_hint = ttk.Label(self._bsf, text="", font=("Segoe UI", 8), foreground="#555555")
        self._browser_hint.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self._browser_combo.bind("<<ComboboxSelected>>", self._on_browser_changed)
        self._on_browser_changed()

        # --- Log ---
        self._lf = ttk.LabelFrame(main, text=self._t("log_frame"), padding=5)
        self._lf.grid(row=4, sticky="nsew")
        self._lf.columnconfigure(0, weight=1)
        self._lf.rowconfigure(0, weight=1)

        self._log_box = scrolledtext.ScrolledText(
            self._lf, height=12, font=("Consolas", 9), state="disabled", wrap="word"
        )
        self._log_box.grid(sticky="nsew")
        self._log_box.tag_configure("info",    foreground="#111111")
        self._log_box.tag_configure("success", foreground="#006600")
        self._log_box.tag_configure("warning", foreground="#885500")
        self._log_box.tag_configure("error",   foreground="#aa0000")

    # --------------------------------------------------------------- i18n UI --

    def _on_lang_changed(self, _event=None):
        self._lang = LANG_OPTIONS.get(self._lang_var.get(), "de")
        self._apply_language()

    def _apply_language(self):
        self._sf.config(text=self._t("status_frame"))
        self._btn_start.config(text=self._t("btn_start"))
        self._btn_stop.config(text=self._t("btn_stop"))
        self._btn_clear.config(text=self._t("btn_clear"))
        self._btn_erase.config(text=self._t("btn_erase"))
        self._lang_label.config(text=self._t("lang_label"))
        self._bsf.config(text=self._t("browser_frame"))
        self._lf.config(text=self._t("log_frame"))
        # Rebuild browser combobox with translated default name, keep selection
        idx = self._browser_combo.current()
        self._browser_combo.config(values=self._browser_display_names())
        self._browser_combo.current(max(0, idx))
        self._on_browser_changed()

    # ----------------------------------------------------------------- log --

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

    def _set_status(self, key: str, color: str):
        self._dot_canvas.itemconfig(self._dot, fill=color)
        self._status_lbl.config(text=self._t(key))

    # --------------------------------------------------------------- browser --

    @staticmethod
    def _detect_browsers() -> dict:
        found = {BROWSER_DEFAULT: None}
        candidates = {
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
        for name, paths in candidates.items():
            for path in paths:
                if os.path.exists(path):
                    found[name] = path
                    break
        return found

    def _browser_display_names(self) -> list:
        names = []
        for key in self._browsers:
            names.append(self._t("browser_default") if key == BROWSER_DEFAULT else key)
        return names

    def _selected_browser_path(self):
        idx = self._browser_combo.current()
        key = list(self._browsers.keys())[max(0, idx)]
        return self._browsers[key]

    def _on_browser_changed(self, _event=None):
        path = self._selected_browser_path()
        hint_key = "hint_default" if path is None else "hint_new_tab"
        self._browser_hint.config(text=self._t(hint_key))

    # --------------------------------------------------------- control -------

    def start(self):
        if not PYSCARD_AVAILABLE:
            self._log(self._t("msg_no_pyscard_btn"), "error")
            return
        try:
            available = readers()
        except Exception as e:
            self._log(self._t("msg_reader_err", e=e), "error")
            return
        if not available:
            self._log(self._t("msg_no_reader_log"), "error")
            self._set_status("status_no_reader", "#cc0000")
            return

        self._reader_lbl.config(text=self._t("reader_prefix") + str(available[0]))
        self._handler = _CardHandler(self)
        self._monitor = CardMonitor()
        self._monitor.addObserver(self._handler)

        self._btn_start.config(state="disabled")
        self._btn_stop.config(state="normal")
        self._set_status("status_waiting", "#009900")
        self._log(self._t("msg_started"), "info")

    def stop(self):
        if self._monitor and self._handler:
            try:
                self._monitor.deleteObserver(self._handler)
            except Exception:
                pass
        self._monitor      = None
        self._handler      = None
        self._current_card = None

        self._btn_start.config(state="normal")
        self._btn_stop.config(state="disabled")
        self._btn_erase.config(state="disabled")
        self._set_status("status_inactive", "#888888")
        self._reader_lbl.config(text="")
        self._log(self._t("msg_stopped"), "info")

    # ------------------------------------------------- card event handlers ---

    def _on_card_added(self, card):
        try:
            conn = card.createConnection()
            conn.connect()

            data, sw1, sw2 = conn.transmit([0xFF, 0xCA, 0x00, 0x00, 0x00])
            if sw1 == 0x90 and sw2 == 0x00:
                uid_str = toHexString(data)
                self._current_card = card
                self.root.after(0, lambda: self._log(self._t("msg_tag_uid", uid=uid_str), "info"))
                self.root.after(0, lambda: self._set_status("status_on_reader", "#0055cc"))
                self.root.after(0, lambda: self._btn_erase.config(state="normal"))

                url = self._read_ndef_url(conn)
                if url:
                    self.root.after(0, lambda u=url: self._log(self._t("msg_url", url=u), "success"))
                    self.root.after(0, lambda u=url: self._open_url(u))
                else:
                    self.root.after(0, lambda: self._log(self._t("msg_no_url"), "warning"))

            conn.disconnect()
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(self._t("msg_read_err", e=e), "error"))

    def _on_card_removed(self):
        self._current_card = None
        self._log(self._t("msg_tag_removed"), "info")
        self._set_status("status_waiting", "#009900")
        self._btn_erase.config(state="disabled")

    def _read_ndef_url(self, conn) -> str | None:
        raw = []
        try:
            for start_page in range(4, 45, 4):
                resp, sw1, sw2 = conn.transmit([0xFF, 0xB0, 0x00, start_page, 0x10])
                if sw1 == 0x90 and sw2 == 0x00:
                    raw.extend(resp)
                    if 0xFE in resp:
                        break
                else:
                    break
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(self._t("msg_ndef_err", e=e), "warning"))
            return None
        return parse_ndef_url(raw) if raw else None

    def _erase_tag(self):
        if self._current_card is None:
            self._log(self._t("msg_erase_no_tag"), "warning")
            return
        threading.Thread(target=self._erase_tag_worker, daemon=True).start()

    def _erase_tag_worker(self):
        try:
            conn = self._current_card.createConnection()
            conn.connect()
            # Write empty NDEF: TLV type 0x03, length 3, empty NDEF record (0xD0 0x00 0x00), terminator 0xFE
            page4 = [0xFF, 0xD6, 0x00, 0x04, 0x04, 0x03, 0x03, 0xD0, 0x00]
            page5 = [0xFF, 0xD6, 0x00, 0x05, 0x04, 0x00, 0xFE, 0x00, 0x00]
            _, sw1, sw2 = conn.transmit(page4)
            if sw1 != 0x90 or sw2 != 0x00:
                raise RuntimeError(f"SW={sw1:02X}{sw2:02X}")
            _, sw1, sw2 = conn.transmit(page5)
            if sw1 != 0x90 or sw2 != 0x00:
                raise RuntimeError(f"SW={sw1:02X}{sw2:02X}")
            conn.disconnect()
            self.root.after(0, lambda: self._log(self._t("msg_erase_ok"), "success"))
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(self._t("msg_erase_err", e=e), "error"))

    def _open_url(self, url: str):
        try:
            path = self._selected_browser_path()
            if path is None:
                webbrowser.open(url)
            else:
                subprocess.Popen([path, url])
        except Exception as e:
            self.root.after(0, lambda e=e: self._log(self._t("msg_browser_err", e=e), "error"))


def main():
    root = tk.Tk()
    app  = NFCURLOpener(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.stop(), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()
