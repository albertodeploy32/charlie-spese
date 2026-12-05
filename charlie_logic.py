"""
Logica di Charlie, senza Streamlit e senza pandas: si puo' provare da sola (vedi tests/).

Un "movimento" e' un dizionario con le colonne della scheda Movimenti:
ID, Voce, Fornitore, Categoria, Chi_Paga, Note, Canone_Base, Addizionale, Totale, Tot_Persona,
Mese_Spesa, Mese_Versamento, Stato_Mese.   (i mesi sono testo 'AAAA-MM')

Stato_Mese:  CHIUSO = definitivo | APERTO = importo ancora da inserire (bolletta in arrivo)
             PIANIFICATO = riga prevista per un mese futuro
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

COLONNE = ["ID", "Voce", "Fornitore", "Categoria", "Chi_Paga", "Note", "Canone_Base", "Addizionale", "Totale",
           "Tot_Persona", "Mese_Spesa", "Mese_Versamento", "Stato_Mese"]
COLONNE_DB = ["Voce", "Fornitore", "Categoria", "Canone_Base", "Ricorrente"]
STATI = ("CHIUSO", "APERTO", "PIANIFICATO")
CONTO_COMUNE = "Conto Comune BPS"
# Voci il cui importo arriva dopo (bollette e simili): vengono create "APERTE" e completate quando l'importo e' noto.
# Autostradali e Carta di credito hanno un canone fisso ma anche una parte variabile quasi ogni mese.
VOCI_DA_COMPLETARE = {"Elettricità", "Gas", "Acqua", "Serv.Autostradali", "Spesa C.Credito Mese"}
# Il bonifico nel conto comune si fa tra fine mese e i primi giorni del mese dopo: fino a questo giorno del mese
# la schermata iniziale mostra ancora il versamento del mese in corso.
GIORNI_TOLLERANZA_BONIFICO = 5

MESI_IT = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno", "Luglio", "Agosto", "Settembre",
           "Ottobre", "Novembre", "Dicembre"]
_ORIGINE_SERIALE = date(1899, 12, 30)       # le date di Google Sheets sono "giorni dal 30/12/1899"
_VERO = {"TRUE", "VERO", "SI", "SÌ", "YES", "1", "X"}


# ------------------------------------------------------------------ mesi
def normalizza_mese(v) -> str:
    """'2026-12' | '2026-12-01' | data di Google Sheets (numero) | 'gg/mm/aaaa' | 'mm/aaaa'  ->  'AAAA-MM'. Vuoto -> ''."""
    if v is None or isinstance(v, bool):
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m")
    if isinstance(v, (int, float)):
        if v != v:                                        # NaN
            return ""
        return (_ORIGINE_SERIALE + timedelta(days=int(v))).strftime("%Y-%m")
    s = str(v).strip()
    if not s or s.lower() in ("nan", "none", "nat"):
        return ""
    for pattern, ordine in ((r"(\d{4})-(\d{1,2})(?:-\d{1,2}.*)?", "ym"), (r"\d{1,2}/(\d{1,2})/(\d{4})", "my"),
                            (r"(\d{1,2})/(\d{4})", "my")):
        m = re.fullmatch(pattern, s)
        if m:
            a, b = (int(m[1]), int(m[2])) if ordine == "ym" else (int(m[2]), int(m[1]))
            if 1 <= b <= 12:
                return f"{a:04d}-{b:02d}"
    raise ValueError(f"mese non riconosciuto: {v!r} (usa il formato AAAA-MM)")


def mese_succ(m: str, n: int = 1) -> str:
    idx = int(m[:4]) * 12 + int(m[5:]) - 1 + n
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def mese_di(d: date) -> str:
    return d.strftime("%Y-%m")


def nome_mese(m: str) -> str:
    try:
        return f"{MESI_IT[int(m[5:]) - 1]} {m[:4]}"
    except (ValueError, IndexError, TypeError):
        return str(m)


def mese_bonifico_default(oggi: date) -> str:
    """Il versamento da mostrare: dal 6 del mese in poi quello del mese dopo, fino al 5 ancora quello in corso."""
    d = oggi - timedelta(days=GIORNI_TOLLERANZA_BONIFICO)
    return mese_succ(mese_di(d))


def scegli_default(opzioni: list[str], target: str) -> str:
    """Il mese piu' vicino a `target` tra le opzioni (se c'e' proprio quello, quello)."""
    if target in opzioni:
        return target
    t = int(target[:4]) * 12 + int(target[5:])
    return min(opzioni, key=lambda m: abs(int(m[:4]) * 12 + int(m[5:]) - t))


# ------------------------------------------------------------------ importi
def parse_euro(testo) -> float | None:
    """'91,85' | '91.85' | '1.162,20 €'  ->  91.85. None se non e' un importo."""
    s = str(testo).strip().replace("€", "").replace(" ", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", s):
        return None
    try:
        return float(Decimal(s))
    except InvalidOperation:
        return None


def eur(x: float) -> str:
    cent = round(float(x) * 100)
    euro, c = divmod(abs(cent), 100)
    return f"{'-' if cent < 0 else ''}{euro:,}".replace(",", ".") + f",{c:02d} €"


def formatta_input(x: float) -> str:
    """Per precompilare un campo importo: 810.0 -> '810,00'. Zero -> campo vuoto."""
    return "" if not x else f"{x:.2f}".replace(".", ",")


def a_numero(v) -> float:
    if v is None or isinstance(v, bool):
        return float(bool(v))
    if isinstance(v, (int, float)):
        return 0.0 if v != v else float(v)
    s = str(v).strip().replace("€", "").replace(" ", "")
    if not s or s.lower() in ("nan", "none"):
        return 0.0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"numero non valido: {v!r}") from None


def a_bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().upper() in _VERO
    if isinstance(v, (int, float)):
        return v == v and v != 0
    return bool(v)


def ripartisci_due(totale: float) -> tuple[float, float]:
    """Divide in due parti senza perdere centesimi: la somma e' sempre uguale al totale."""
    cent = round(totale * 100)
    a = (cent + 1) // 2
    return a / 100, (cent - a) / 100


# ------------------------------------------------------------------ pulizia di cio' che arriva dal foglio
def _testo(v) -> str:
    if v is None or (isinstance(v, float) and v != v):
        return ""
    return str(v).strip()


def ricalcola(r: dict) -> dict:
    r["Totale"] = round(r["Canone_Base"] + r["Addizionale"], 2)
    r["Tot_Persona"] = ripartisci_due(r["Totale"])[0]       # stesso metodo della schermata: niente centesimi persi
    return r


def pulisci_movimenti(righe: list[dict]) -> list[dict]:
    """Rende i dati del foglio affidabili: tipi giusti, mesi 'AAAA-MM', ID unici, totali ricalcolati."""
    out, visti = [], set()
    for n, g in enumerate(righe, start=2):
        if all(_testo(v) == "" for v in g.values()):
            continue
        try:
            r = {
                "ID": None, "Voce": _testo(g.get("Voce")), "Fornitore": _testo(g.get("Fornitore")),
                "Categoria": _testo(g.get("Categoria")), "Chi_Paga": _testo(g.get("Chi_Paga")) or CONTO_COMUNE,
                "Note": _testo(g.get("Note")), "Canone_Base": a_numero(g.get("Canone_Base")),
                "Addizionale": a_numero(g.get("Addizionale")), "Totale": 0.0, "Tot_Persona": 0.0,
                "Mese_Spesa": normalizza_mese(g.get("Mese_Spesa")),
                "Mese_Versamento": normalizza_mese(g.get("Mese_Versamento")),
                "Stato_Mese": _testo(g.get("Stato_Mese")).upper() or "CHIUSO",
            }
            if _testo(g.get("ID")):
                r["ID"] = int(a_numero(g.get("ID")))
        except ValueError as e:
            raise ValueError(f"scheda Movimenti, riga {n}: {e}") from None
        if r["Stato_Mese"] not in STATI:
            raise ValueError(f"scheda Movimenti, riga {n}: Stato_Mese '{r['Stato_Mese']}' non valido (usa {', '.join(STATI)})")
        if not r["Mese_Spesa"]:
            raise ValueError(f"scheda Movimenti, riga {n}: manca Mese_Spesa")
        if r["ID"] in visti:
            r["ID"] = None                                 # ID doppio: ne assegno uno nuovo
        if r["ID"] is not None:
            visti.add(r["ID"])
        out.append(ricalcola(r))
    prossimo = max(visti, default=0) + 1
    for r in out:
        if r["ID"] is None:
            r["ID"], prossimo = prossimo, prossimo + 1
    return out


def pulisci_database(righe: list[dict]) -> list[dict]:
    out = []
    for g in righe:
        if not _testo(g.get("Voce")):
            continue
        out.append({"Voce": _testo(g.get("Voce")), "Fornitore": _testo(g.get("Fornitore")),
                    "Categoria": _testo(g.get("Categoria")), "Canone_Base": a_numero(g.get("Canone_Base")),
                    "Ricorrente": a_bool(g.get("Ricorrente"))})
    return out


def righe_per_foglio(righe: list[dict]) -> list[list]:
    """Movimenti pronti da scrivere: ordinati per ID, colonne nell'ordine del foglio, totali ricalcolati."""
    return [[ricalcola(dict(r))[c] for c in COLONNE] for r in sorted(righe, key=lambda r: r["ID"])]


# ------------------------------------------------------------------ calcoli per le schermate
def riepilogo_versamento(righe: list[dict], mese: str) -> dict:
    voci = sorted((r for r in righe if r["Mese_Versamento"] == mese), key=lambda r: -r["Totale"])
    return {"totale": round(sum(r["Totale"] for r in voci), 2),
            "previsto": round(sum(r["Totale"] for r in voci if r["Stato_Mese"] == "PIANIFICATO"), 2),
            "n": len(voci), "voci": voci}


def bollette_aperte(righe: list[dict]) -> list[dict]:
    return sorted((r for r in righe if r["Stato_Mese"] == "APERTO"), key=lambda r: (r["Mese_Spesa"], r["Voce"]))


def per_categoria(righe: list[dict], fino_a: str) -> list[tuple[str, float]]:
    tot: dict[str, float] = {}
    for r in righe:
        if r["Stato_Mese"] != "PIANIFICATO" and r["Totale"] > 0 and r["Mese_Spesa"] <= fino_a:
            tot[r["Categoria"]] = tot.get(r["Categoria"], 0.0) + r["Totale"]
    return sorted(((c, round(v, 2)) for c, v in tot.items()), key=lambda x: -x[1])


def andamento(righe: list[dict], fino_a: str, n: int = 12) -> list[tuple[str, float]]:
    tot: dict[str, float] = {}
    for r in righe:
        if r["Stato_Mese"] != "PIANIFICATO" and r["Totale"] > 0 and r["Mese_Spesa"] <= fino_a:
            tot[r["Mese_Spesa"]] = tot.get(r["Mese_Spesa"], 0.0) + r["Totale"]
    return [(m, round(tot[m], 2)) for m in sorted(tot)[-n:]]


# ------------------------------------------------------------------ modifiche (ognuna ritorna una NUOVA lista)
def nuovo_id(righe: list[dict]) -> int:
    return max((r["ID"] for r in righe), default=0) + 1


def _nuova_riga(righe, voce: dict, canone, addiz, mese_spesa, mese_vers, stato, nota="") -> dict:
    return ricalcola({"ID": nuovo_id(righe), "Voce": voce["Voce"], "Fornitore": voce["Fornitore"],
                      "Categoria": voce["Categoria"], "Chi_Paga": CONTO_COMUNE, "Note": nota, "Canone_Base": canone,
                      "Addizionale": addiz, "Totale": 0.0, "Tot_Persona": 0.0, "Mese_Spesa": mese_spesa,
                      "Mese_Versamento": mese_vers, "Stato_Mese": stato})


def aggiungi_spesa(righe, voce: dict, importo_tot: float, mese_spesa: str, mese_vers: str, nota: str = ""):
    """Come nell'app originale: se l'importo copre il canone base, il resto e' la parte variabile."""
    if importo_tot <= 0:
        raise ValueError("Inserisci un importo maggiore di 0 €.")
    canone = voce["Canone_Base"] if importo_tot >= voce["Canone_Base"] else 0.0
    nuova = _nuova_riga(righe, voce, canone, round(importo_tot - canone, 2), mese_spesa, mese_vers, "CHIUSO", nota.strip())
    return righe + [nuova], nuova


def completa_bolletta(righe, id_riga: int, importo: float, mese_vers: str):
    if importo <= 0:
        raise ValueError("Inserisci un importo maggiore di 0 €.")
    out, trovata = [], None
    for r in righe:
        if r["ID"] == id_riga:
            if r["Stato_Mese"] != "APERTO":
                raise ValueError("Questa bolletta risulta già completata (forse l'ha inserita l'altra persona).")
            r = ricalcola({**r, "Addizionale": importo, "Mese_Versamento": mese_vers, "Stato_Mese": "CHIUSO"})
            trovata = r
        out.append(r)
    if trovata is None:
        raise ValueError("Bolletta non trovata (forse è stata eliminata).")
    return out, trovata


def crea_spese_fisse(righe, db: list[dict], mese: str):
    """Prepara le voci ricorrenti di un mese SENZA duplicare quelle che esistono gia'.
    Le righe PIANIFICATE di quel mese vengono 'attivate'; le altre gia' presenti restano come sono."""
    out, creati, attivati, presenti = [dict(r) for r in righe], 0, 0, 0
    vers = mese_succ(mese)
    for v in (x for x in db if x["Ricorrente"]):
        aperta = v["Voce"] in VOCI_DA_COMPLETARE
        esistenti = [r for r in out if r["Voce"] == v["Voce"] and r["Mese_Spesa"] == mese]
        if not esistenti:
            out.append(_nuova_riga(out, v, v["Canone_Base"], 0.0, mese, "" if aperta else vers, "APERTO" if aperta else "CHIUSO"))
            creati += 1
        elif any(r["Stato_Mese"] == "PIANIFICATO" for r in esistenti):
            for r in esistenti:
                if r["Stato_Mese"] == "PIANIFICATO":
                    r["Stato_Mese"] = "APERTO" if aperta else "CHIUSO"
                    r["Mese_Versamento"] = "" if aperta else (r["Mese_Versamento"] or vers)
                    ricalcola(r)
            attivati += 1
        else:
            presenti += 1
    return out, {"creati": creati, "attivati": attivati, "gia_presenti": presenti}


def elimina_movimento(righe, id_riga: int):
    if not any(r["ID"] == id_riga for r in righe):
        raise ValueError("Movimento non trovato (forse è già stato eliminato).")
    return [r for r in righe if r["ID"] != id_riga]


def applica_modifiche(righe, modifiche: list[dict], db: list[dict] | None = None):
    """Applica le modifiche fatte nella tabella (solo le righe cambiate). Campi: Mese_Spesa, Mese_Versamento,
    Voce, Totale, Stato_Mese, Note. Se cambia la Voce, Fornitore e Categoria si aggiornano dal catalogo."""
    per_id = {m["ID"]: m for m in modifiche}
    catalogo = {v["Voce"]: v for v in (db or [])}
    out = []
    for r in righe:
        m = per_id.get(r["ID"])
        if m is None:
            out.append(r)
            continue
        r = dict(r)
        if "Mese_Spesa" in m:
            r["Mese_Spesa"] = normalizza_mese(m["Mese_Spesa"])
            if not r["Mese_Spesa"]:
                raise ValueError("Il mese della spesa non può essere vuoto.")
        if "Mese_Versamento" in m:
            r["Mese_Versamento"] = normalizza_mese(m["Mese_Versamento"])
        if "Stato_Mese" in m:
            if m["Stato_Mese"] not in STATI:
                raise ValueError(f"Stato non valido: {m['Stato_Mese']}")
            r["Stato_Mese"] = m["Stato_Mese"]
        if "Note" in m:
            r["Note"] = _testo(m["Note"])
        if "Voce" in m and _testo(m["Voce"]) and _testo(m["Voce"]) != r["Voce"]:
            r["Voce"] = _testo(m["Voce"])
            if r["Voce"] in catalogo:
                r["Fornitore"], r["Categoria"] = catalogo[r["Voce"]]["Fornitore"], catalogo[r["Voce"]]["Categoria"]
        if "Totale" in m:
            r["Addizionale"] = round(a_numero(m["Totale"]) - r["Canone_Base"], 2)
        out.append(ricalcola(r))
    return out
