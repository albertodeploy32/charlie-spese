"""
Collegamento a Google Sheets (via `gspread`). Usa gli stessi "secrets" gia' previsti dall'app originale:

    [connections.gsheets]
    spreadsheet = "https://docs.google.com/spreadsheets/d/..."     # URL (o nome) del foglio
    type = "service_account"  project_id = "..."  private_key = "..."  client_email = "..."  ...   # dal file JSON

Differenze volute rispetto alla libreria usata prima: si scrive sempre in modalita' "grezza" (un mese come
'2026-12' resta testo e Google non lo trasforma in data), e quando una tabella si accorcia le righe in piu'
vengono svuotate. Ogni errore diventa un messaggio in italiano che spiega cosa controllare.
"""
from __future__ import annotations


import re


def normalizza_chiave_privata(chiave):
    """Rimette in ordine una chiave PEM incollata male nei Secrets: "\\n" scritti come testo, righe unite da spazi,
    virgolette in piu', rientri, a capo di Windows. Se non riconosce una chiave la lascia com'e'."""
    if not isinstance(chiave, str):
        return chiave
    s = chiave.strip().strip("\"'").replace("\\\\n", "\n").replace("\\n", "\n").replace("\r", "")
    m = re.search(r"-----BEGIN ([A-Z ]+)-----(.*?)-----END \1-----", s, re.S)
    if not m:
        return chiave
    corpo = re.sub(r"[^A-Za-z0-9+/=]", "", m.group(2))            # tolgo spazi, a capo e rientri: resta solo il contenuto
    righe = [corpo[i:i + 64] for i in range(0, len(corpo), 64)]
    return f"-----BEGIN {m.group(1)}-----\n" + "\n".join(righe) + f"\n-----END {m.group(1)}-----\n"


class ErroreFoglio(Exception):
    """Problema con il foglio Google: il testo e' pensato per essere mostrato all'utente."""


def _lettera(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cella(v):
    if v is None or (isinstance(v, float) and v != v):
        return ""
    return v


def _spiega(e: Exception, cosa: str) -> ErroreFoglio:
    t = f"{type(e).__name__}: {e}"
    low = t.lower()
    if "pem" in low or "malformedframing" in low or "private key" in low:
        aiuto = ("La chiave privata (private_key) nei Secrets è rovinata. Aprila di nuovo dal file JSON dell'account di servizio "
                 "e copia tutto il valore di \"private_key\" (da -----BEGIN fino a -----END) dentro le virgolette, su una sola riga.")
    elif "403" in t or "permission" in low or "forbidden" in low:
        aiuto = "Il foglio non è condiviso come Editor con l'indirizzo client_email dell'account di servizio (o l'API Google Sheets non è abilitata)."
    elif "404" in t or "not found" in low or "notfound" in low:
        aiuto = "Foglio non trovato: controlla l'indirizzo in 'spreadsheet' nei secrets."
    elif "429" in t or "quota" in low:
        aiuto = "Troppe richieste a Google: aspetta un minuto e riprova."
    elif "has not been used" in low or "disabled" in low:
        aiuto = "L'API Google Sheets (o Drive) non è abilitata nel progetto Google Cloud."
    else:
        aiuto = "Controlla i secrets e la condivisione del foglio."
    return ErroreFoglio(f"{cosa}. {aiuto}\n\nDettaglio tecnico: {t[:300]}")


class Fogli:
    def __init__(self, spreadsheet):
        self.sh = spreadsheet
        self._ws = {}

    @classmethod
    def da_secrets(cls, secrets) -> "Fogli":
        try:
            cfg = dict(secrets["connections"]["gsheets"])
        except Exception:                                    # noqa: BLE001
            raise ErroreFoglio("Mancano i secrets: nelle impostazioni dell'app (Secrets) serve la sezione [connections.gsheets] "
                               "con l'indirizzo del foglio e i dati dell'account di servizio (vedi GUIDA.md).") from None
        url = cfg.pop("spreadsheet", None)
        cfg.pop("worksheet", None)
        if not url:
            raise ErroreFoglio("Nei secrets, sotto [connections.gsheets], manca la riga spreadsheet = \"indirizzo del foglio\".")
        if not cfg.get("client_email") or not cfg.get("private_key"):
            raise ErroreFoglio("Nei secrets, sotto [connections.gsheets], mancano client_email e/o private_key "
                               "(copiali dal file JSON dell'account di servizio).")
        cfg["private_key"] = normalizza_chiave_privata(cfg["private_key"])
        try:
            import gspread
        except ImportError:
            raise ErroreFoglio("Manca la libreria gspread: controlla requirements.txt.") from None
        try:
            gc = gspread.service_account_from_dict(cfg)
            sh = gc.open_by_url(url) if str(url).startswith("http") else gc.open(url)
        except Exception as e:                               # noqa: BLE001
            raise _spiega(e, "Non riesco ad aprire il foglio Google") from e
        return cls(sh)

    def _foglio(self, tab: str):
        if tab not in self._ws:
            try:
                self._ws[tab] = self.sh.worksheet(tab)
            except Exception as e:                           # noqa: BLE001
                if type(e).__name__ == "WorksheetNotFound":
                    raise ErroreFoglio(f"Nel foglio Google manca la scheda '{tab}' (i nomi esatti sono 'Movimenti' e "
                                       f"'Database_Costi'). Importa il file Charlie_Database_GoogleSheets.xlsx.") from e
                raise _spiega(e, f"Non riesco a leggere la scheda '{tab}'") from e
        return self._ws[tab]

    def leggi(self, tab: str) -> list[dict]:
        ws = self._foglio(tab)
        try:
            return ws.get_all_records(value_render_option="UNFORMATTED_VALUE")
        except Exception as e:                               # noqa: BLE001
            raise _spiega(e, f"Non riesco a leggere la scheda '{tab}'") from e

    def scrivi(self, tab: str, intestazioni: list[str], righe: list[list]) -> None:
        """Riscrive l'intera tabella. Prima scrive i dati nuovi, poi svuota le righe in eccesso:
        nessun momento in cui la scheda resta vuota."""
        ws = self._foglio(tab)
        dati = [list(intestazioni)] + [[_cella(x) for x in r] for r in righe]
        try:
            esistenti = len(ws.get_all_values())
            if len(dati) > ws.row_count:
                ws.add_rows(len(dati) - ws.row_count + 20)
            if len(intestazioni) > ws.col_count:
                ws.add_cols(len(intestazioni) - ws.col_count)
            ws.update(values=dati, range_name="A1")
            if esistenti > len(dati):
                ws.batch_clear([f"A{len(dati) + 1}:{_lettera(len(intestazioni))}{esistenti}"])
        except Exception as e:                               # noqa: BLE001
            raise _spiega(e, f"Non riesco a salvare nella scheda '{tab}'") from e
