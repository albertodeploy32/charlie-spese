"""Schermate di Charlie (Streamlit). Aspetto e schede come nell'app originale; logica in charlie_logic.py,
collegamento a Google in charlie_sheets.py."""
from __future__ import annotations

import hmac
import html
import io
from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st

import charlie_logic as L
import charlie_sheets as S

ROMA = ZoneInfo("Europe/Rome")          # il server di Streamlit e' in UTC: i mesi li conto sull'ora italiana
ICONA_CATEGORIA = {"Mutuo": "🏡", "Bollette": "⚡", "Ulteriori": "💳", "Intrattenimento": "🎬", "Manutenzione": "🛠️",
                   "Polizze": "🛡️", "Viaggi": "✈️", "Matrimonio": "💍"}

CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; }
    .block-container { padding-top: 1.2rem; padding-bottom: 4rem; max-width: 780px; }
    #MainMenu {visibility: hidden;} footer {visibility: hidden;} header {visibility: hidden;}
    .hero-card { background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%); color: #FFFFFF; padding: 26px 24px;
        border-radius: 22px; box-shadow: 0 12px 28px rgba(15, 23, 42, 0.18); margin-bottom: 18px; }
    .hero-subtitle { font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.08em; color: #94A3B8; font-weight: 600; margin-bottom: 6px; }
    .hero-amount { font-size: 2.6rem; font-weight: 800; letter-spacing: -0.03em; color: #FFFFFF; line-height: 1.1; margin-bottom: 18px; }
    .split-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .split-box { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.12); border-radius: 14px; padding: 12px 14px; }
    .split-name { font-size: 0.8rem; color: #CBD5E1; font-weight: 500; }
    .split-val { font-size: 1.35rem; font-weight: 700; color: #34D399; margin-top: 2px; }
    .tx-card { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 16px; padding: 14px 16px; margin-bottom: 10px;
        display: flex; justify-content: space-between; align-items: center; box-shadow: 0 2px 6px rgba(15,23,42,0.03); }
    .tx-title { font-weight: 700; font-size: 0.98rem; color: #0F172A; }
    .tx-meta { font-size: 0.8rem; color: #64748B; margin-top: 2px; }
    .tx-right { text-align: right; }
    .tx-price { font-weight: 800; font-size: 1.05rem; color: #0F172A; }
    .tx-half { font-size: 0.78rem; font-weight: 600; color: #059669; }
    .stButton>button { width: 100%; border-radius: 14px; height: 3.2em; font-weight: 700; font-size: 0.95rem; border: none;
        box-shadow: 0 4px 12px rgba(15,23,42,0.08); transition: transform 0.15s ease; }
    .stButton>button:active { transform: scale(0.98); }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; background-color: #F1F5F9; padding: 6px; border-radius: 16px; }
    .stTabs [data-baseweb="tab"] { border-radius: 12px; padding: 10px 16px; font-weight: 600; color: #475569; }
    .stTabs [aria-selected="true"] { background-color: #FFFFFF !important; color: #0F172A !important; box-shadow: 0 2px 8px rgba(15,23,42,0.08); }
</style>
"""


def oggi() -> date:
    return datetime.now(ROMA).date()


def esc(x) -> str:
    return html.escape(str(x))


# ------------------------------------------------------------------ accesso
def password_ok() -> bool:
    if st.session_state.get("autenticato"):
        return True
    try:
        atteso = st.secrets.get("APP_PASSWORD")
    except Exception:                                        # noqa: BLE001
        atteso = None
    st.markdown("""<div style='text-align:center;margin:40px 0 24px;'><div style='font-size:3.5rem;'>🐶</div>
        <h1 style='margin:0;font-weight:800;color:#0F172A;'>Charlie</h1>
        <p style='color:#64748B;font-size:1rem;'>Il tuo assistente per le spese di casa • 50 / 50</p></div>""", unsafe_allow_html=True)
    if not atteso:
        st.error("Manca la password dell'app. Nei Secrets di Streamlit aggiungi la riga:  APP_PASSWORD = \"scegli-una-password\"")
        return False
    pwd = st.text_input("Password", type="password", placeholder="Inserisci la password familiare...", label_visibility="collapsed", key="pwd")
    if st.button("Entra in Charlie →", type="primary", key="entra"):
        if hmac.compare_digest(pwd.encode(), str(atteso).encode()):
            st.session_state["autenticato"] = True
            st.rerun()
        else:
            st.error("Password errata, riprova.")
    return False


# ------------------------------------------------------------------ dati
@st.cache_resource(ttl=3600, show_spinner=False)
def connessione():
    return S.Fogli.da_secrets(st.secrets)


@st.cache_data(ttl=20, show_spinner=False)
def leggi_tutto():
    f = connessione()
    return L.pulisci_movimenti(f.leggi("Movimenti")), L.pulisci_database(f.leggi("Database_Costi"))


def modifica(fn):
    """Rilegge i dati FRESCHI dal foglio, applica la modifica e riscrive: cosi' non si cancella il lavoro
    fatto nel frattempo dall'altra persona. fn(righe, db) deve ritornare (nuove_righe, info)."""
    f = connessione()
    righe = L.pulisci_movimenti(f.leggi("Movimenti"))
    db = L.pulisci_database(f.leggi("Database_Costi"))
    nuove, info = fn(righe, db)
    f.scrivi("Movimenti", L.COLONNE, L.righe_per_foglio(nuove))
    st.cache_data.clear()
    return info


def flash(tipo: str, testo: str):
    st.session_state["_flash"] = (tipo, testo)


def mostra_flash():
    m = st.session_state.pop("_flash", None)
    if m:
        getattr(st, m[0])(m[1])


def azione(fn, messaggio):
    """Esegue una modifica da un pulsante. Il messaggio (successo o errore) resta visibile al giro dopo."""
    try:
        info = fn()
        flash("success", messaggio(info) if callable(messaggio) else messaggio)
        return True
    except (ValueError, S.ErroreFoglio) as e:
        flash("error", str(e))
        return False
    except Exception as e:                                   # noqa: BLE001
        flash("error", f"Errore imprevisto, riprova tra poco. Dettaglio: {type(e).__name__}: {e}")
        return False


# ------------------------------------------------------------------ azioni dei pulsanti
def mesi_selettore() -> list[str]:
    m = L.mese_di(oggi())
    return [L.mese_succ(m, d) for d in range(-12, 7)]


def azione_bolletta():
    s = st.session_state
    importo = L.parse_euro(s.get("b_imp", ""))
    if importo is None:
        return flash("error", "Importo non valido: usa cifre e una virgola, ad esempio 91,85")
    if azione(lambda: modifica(lambda r, db: L.completa_bolletta(r, s["b_id"], importo, s["b_mese"])),
              lambda n: f"Bolletta registrata: {n['Voce']} {L.eur(n['Totale'])}, da versare a {L.nome_mese(s['b_mese'])}."):
        s["b_imp"] = ""
        s.pop("b_id", None)


def azione_nuova_spesa(voci):
    s = st.session_state
    campo = f"n_imp_{s['n_voce']}"
    importo = L.parse_euro(s.get(campo, ""))
    if importo is None:
        return flash("error", "Importo non valido: usa cifre e una virgola, ad esempio 91,85")
    voce = next(v for v in voci if v["Voce"] == s["n_voce"])
    if azione(lambda: modifica(lambda r, db: L.aggiungi_spesa(r, voce, importo, s["n_ms"], s["n_mv"], s.get("n_nota", ""))),
              lambda n: f"Fatto! Aggiunti {L.eur(n['Totale'])} ({L.eur(n['Tot_Persona'])} a testa) per {L.nome_mese(n['Mese_Versamento'])}."):
        s.pop(campo, None)                    # il campo torna a proporre il canone base della voce
        s["n_nota"] = ""


def azione_spese_fisse():
    s = st.session_state
    azione(lambda: modifica(lambda r, db: L.crea_spese_fisse(r, db, s["init_m"])),
           lambda i: (f"{L.nome_mese(s['init_m'])}: {i['creati']} voci create, {i['attivati']} attivate dal piano, "
                      f"{i['gia_presenti']} già presenti (non toccate)."))


def azione_salva_modifiche():
    s = st.session_state
    mod = s.get("_modifiche") or []
    if not mod:
        return flash("info", "Nessuna modifica da salvare.")
    azione(lambda: modifica(lambda r, db: (L.applica_modifiche(r, mod, db), None)), f"Salvate {len(mod)} modifiche.")


def azione_elimina():
    s = st.session_state
    if not s.get("del_ok"):
        return flash("error", "Spunta «Confermo l'eliminazione» per procedere.")
    if azione(lambda: modifica(lambda r, db: (L.elimina_movimento(r, s["del_id"]), None)), "Movimento eliminato."):
        s["del_ok"] = False
        s.pop("del_id", None)


# ------------------------------------------------------------------ schede
def scheda_home(righe):
    mesi = sorted({r["Mese_Versamento"] for r in righe if r["Mese_Versamento"]}, reverse=True)
    if not mesi:
        st.info("Nessun versamento registrato per ora. Vai su **➕ Aggiungi** per iniziare!")
        return
    mese = st.selectbox("Mese in cui saldare i conti:", mesi, index=mesi.index(L.scegli_default(mesi, L.mese_bonifico_default(oggi()))),
                        format_func=L.nome_mese, key="home_mese")
    v = L.riepilogo_versamento(righe, mese)
    a, b = L.ripartisci_due(v["totale"])
    st.markdown(f"""<div class="hero-card">
        <div class="hero-subtitle">Totale da coprire • {esc(L.nome_mese(mese))}</div>
        <div class="hero-amount">{esc(L.eur(v['totale']))}</div>
        <div class="split-grid">
            <div class="split-box"><div class="split-name">👨🏻 Quota Alberto (50%)</div><div class="split-val">{esc(L.eur(a))}</div></div>
            <div class="split-box"><div class="split-name">👩🏻 Quota Sara (50%)</div><div class="split-val">{esc(L.eur(b))}</div></div>
        </div></div>""", unsafe_allow_html=True)
    if v["previsto"]:
        st.caption(f"Di cui {L.eur(v['previsto'])} sono importi previsti (righe pianificate, non ancora confermate).")
    n_aperte = len(L.bollette_aperte(righe))
    if n_aperte:
        st.info(f"⏳ {n_aperte} bollette aspettano l'importo: le trovi nella scheda **➕ Aggiungi**.")
    st.markdown(f"#### Spese incluse ({v['n']})")
    if not v["voci"]:
        st.info("Nessuna spesa registrata per questo mese. Vai su **➕ Aggiungi** per iniziare!")
    for r in v["voci"]:
        nota = f" • {esc(r['Note'])}" if r["Note"] else ""
        previsto = " • previsto" if r["Stato_Mese"] == "PIANIFICATO" else ""
        st.markdown(f"""<div class="tx-card"><div>
            <div class="tx-title">{ICONA_CATEGORIA.get(r['Categoria'], '💸')} {esc(r['Voce'])}</div>
            <div class="tx-meta">Spesa di {esc(L.nome_mese(r['Mese_Spesa']))}{nota}{previsto}</div></div>
            <div class="tx-right"><div class="tx-price">{esc(L.eur(r['Totale']))}</div>
            <div class="tx-half">{esc(L.eur(r['Tot_Persona']))} a testa</div></div></div>""", unsafe_allow_html=True)


def scheda_aggiungi(righe, db):
    mesi = mesi_selettore()
    corrente, prossimo = L.mese_di(oggi()), L.mese_succ(L.mese_di(oggi()))
    aperte = L.bollette_aperte(righe)
    if aperte:
        st.warning(f"⏳ Hai **{len(aperte)} bollette in attesa** di importo finale:")
        with st.container(border=True):
            opzioni = {r["ID"]: f"{r['Voce']} — competenza {L.nome_mese(r['Mese_Spesa'])}" for r in aperte}
            st.selectbox("Quale bolletta è arrivata?", list(opzioni), format_func=lambda i: opzioni[i], key="b_id")
            c1, c2 = st.columns(2)
            c1.text_input("Importo bolletta (€)", key="b_imp", placeholder="es. 91,85")
            c2.selectbox("In che mese la paghi?", mesi, index=mesi.index(corrente), format_func=L.nome_mese, key="b_mese")
            st.button("✅ Salva Importo Bolletta", type="primary", key="b_salva", on_click=azione_bolletta)
        st.divider()

    st.markdown("#### Nuova spesa o estratto conto")
    voci = sorted(db, key=lambda v: v["Voce"].lower())
    with st.container(border=True):
        if not voci:
            st.warning("Il catalogo (scheda Database_Costi) è vuoto.")
            return
        voce = next(v for v in voci if v["Voce"] == st.selectbox("1. Cosa hai pagato?", [v["Voce"] for v in voci], key="n_voce"))
        # senza `key` il campo si ripristina da solo quando si cambia voce, riproponendo il canone base
        st.text_input("2. Quanto hai speso in totale? (€)", value=L.formatta_input(voce["Canone_Base"]), key=f"n_imp_{voce['Voce']}")
        c3, c4 = st.columns(2)
        c3.selectbox("Mese della spesa", mesi, index=mesi.index(corrente), format_func=L.nome_mese, key="n_ms")
        c4.selectbox("Mese in cui saldare", mesi, index=mesi.index(prossimo), format_func=L.nome_mese, key="n_mv")
        st.text_input("Nota opzionale", placeholder="Es. Estratto conto Visa, Spesa Esselunga...", key="n_nota")
        st.button("💾 Registra Spesa", type="primary", key="n_salva", on_click=azione_nuova_spesa, args=(voci,))

    with st.expander("⚡ Prepara le spese fisse di un nuovo mese (Mutuo, Bollette...)"):
        ricorrenti = [v for v in db if v["Ricorrente"]]
        elenco = ", ".join(f"{v['Voce']} ({L.eur(v['Canone_Base'])})" if v["Canone_Base"] else v["Voce"] for v in ricorrenti)
        st.caption(f"Prepara le voci ricorrenti: {elenco}. Quelle con importo variabile ({', '.join(sorted(L.VOCI_DA_COMPLETARE))}) "
                   f"restano «in attesa» finché non inserisci l'importo. Le voci già presenti nel mese **non vengono duplicate**.")
        st.selectbox("Scegli il mese da inizializzare:", mesi, index=mesi.index(corrente), format_func=L.nome_mese, key="init_m")
        st.button("🚀 Crea Spese Fisse del Mese", key="init_salva", on_click=azione_spese_fisse)


def scheda_analisi(righe, db):
    import pandas as pd
    import plotly.express as px
    fino_a = L.mese_di(oggi())
    cat = L.per_categoria(righe, fino_a)
    if cat:
        st.markdown("#### Dove vanno le spese di casa")
        fig = px.pie(names=[c for c, _ in cat], values=[v for _, v in cat], hole=0.55,
                     color_discrete_sequence=["#0F172A", "#10B981", "#3B82F6", "#F59E0B", "#8B5CF6", "#EC4899"])
        fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=300)
        st.plotly_chart(fig, width="stretch")
        st.markdown("#### Andamento ultimi 12 mesi")
        trend = L.andamento(righe, fino_a)
        fig2 = px.bar(x=[L.nome_mese(m) for m, _ in trend], y=[v for _, v in trend], color_discrete_sequence=["#10B981"])
        fig2.update_layout(xaxis_title="", yaxis_title="Totale (€)", margin=dict(t=10, b=10, l=10, r=10), height=280)
        st.plotly_chart(fig2, width="stretch")

    with st.expander("✏️ Modifica o elimina movimenti"):
        mesi = sorted({r["Mese_Spesa"] for r in righe}, reverse=True)
        mese = st.selectbox("Mese di spesa da modificare:", mesi, index=mesi.index(L.scegli_default(mesi, fino_a)),
                            format_func=L.nome_mese, key="ed_mese")
        del_righe = sorted((r for r in righe if r["Mese_Spesa"] == mese), key=lambda r: r["ID"])
        cols = ["ID", "Voce", "Totale", "Mese_Spesa", "Mese_Versamento", "Stato_Mese", "Note"]
        originale = [{c: r[c] for c in cols} for r in del_righe]
        df = pd.DataFrame(originale, columns=cols)
        st.caption("Modifica le celle e premi «Salva Modifiche». I mesi si scrivono come AAAA-MM (es. 2027-01).")
        edited = st.data_editor(
            df, num_rows="fixed", hide_index=True, width="stretch", key=f"editor_{mese}", disabled=["ID"],
            column_config={"Stato_Mese": st.column_config.SelectboxColumn("Stato", options=list(L.STATI), required=True),
                           "Totale": st.column_config.NumberColumn("Totale €", format="%.2f"),
                           "Mese_Spesa": st.column_config.TextColumn("Mese spesa"),
                           "Mese_Versamento": st.column_config.TextColumn("Mese versamento")})
        nuovi = edited.to_dict("records")
        st.session_state["_modifiche"] = [n for o, n in zip(originale, nuovi) if o != n]
        st.button("💾 Salva Modifiche", key="ed_salva", on_click=azione_salva_modifiche)
        st.divider()
        if del_righe:
            opz = {r["ID"]: f"{r['Voce']} — {L.eur(r['Totale'])} (n. {r['ID']})" for r in del_righe}
            st.selectbox("Movimento da eliminare:", list(opz), format_func=lambda i: opz[i], key="del_id")
            st.checkbox("Confermo l'eliminazione", key="del_ok")
            st.button("🗑️ Elimina movimento", key="del_salva", on_click=azione_elimina)

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame([dict(zip(L.COLONNE, riga)) for riga in L.righe_per_foglio(righe)], columns=L.COLONNE).to_excel(w, index=False, sheet_name="Movimenti")
        pd.DataFrame(db, columns=L.COLONNE_DB).to_excel(w, index=False, sheet_name="Database_Costi")
    st.download_button("⬇️ Scarica Backup Excel", data=buf.getvalue(), file_name=f"Charlie_Spese_{oggi()}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="backup")


# ------------------------------------------------------------------ main
def main():
    st.set_page_config(page_title="Charlie • Spese Famiglia", page_icon="🐶", layout="centered", initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    if not password_ok():
        return
    try:
        righe, db = leggi_tutto()
    except (S.ErroreFoglio, ValueError) as e:
        st.error("Non riesco a leggere i dati dal foglio Google.")
        st.markdown(str(e))
        st.button("Riprova", key="riprova", on_click=st.cache_data.clear)
        return
    col_logo, col_badge = st.columns([3, 1])
    col_logo.markdown("<h2 style='margin:0;font-weight:800;color:#0F172A;'>🐶 Charlie</h2>", unsafe_allow_html=True)
    col_badge.markdown("<div style='text-align:right;padding-top:8px;font-size:0.78rem;color:#059669;font-weight:700;'>● Online</div>", unsafe_allow_html=True)
    mostra_flash()
    # Le etichette delle schede NON cambiano mai: se cambiassero, dopo ogni salvataggio si tornerebbe alla prima scheda.
    tab_home, tab_add, tab_stats = st.tabs(["🏠 Bonifico Mese", "➕ Aggiungi", "📊 Analisi & Storico"])
    with tab_home:
        scheda_home(righe)
    with tab_add:
        scheda_aggiungi(righe, db)
    with tab_stats:
        scheda_analisi(righe, db)
