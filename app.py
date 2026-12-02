import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
import plotly.express as px
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import io

# ==============================================================================
# 1. CONFIGURAZIONE & DESIGN SYSTEM FINTECH (Mobile-First per iPhone & Mac)
# ==============================================================================
st.set_page_config(
    page_title="Charlie • Spese Famiglia",
    page_icon="🐶",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 4rem;
        max-width: 780px;
    }

    /* Nasconde elementi superflui di Streamlit */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    /* Hero Card Bonifico */
    .hero-card {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        color: #FFFFFF;
        padding: 26px 24px;
        border-radius: 22px;
        box-shadow: 0 12px 28px rgba(15, 23, 42, 0.18);
        margin-bottom: 18px;
    }
    .hero-subtitle {
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #94A3B8;
        font-weight: 600;
        margin-bottom: 6px;
    }
    .hero-amount {
        font-size: 2.6rem;
        font-weight: 800;
        letter-spacing: -0.03em;
        color: #FFFFFF;
        line-height: 1.1;
        margin-bottom: 18px;
    }
    .split-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 12px;
    }
    .split-box {
        background: rgba(255, 255, 255, 0.08);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 14px;
        padding: 12px 14px;
    }
    .split-name {
        font-size: 0.8rem;
        color: #CBD5E1;
        font-weight: 500;
    }
    .split-val {
        font-size: 1.35rem;
        font-weight: 700;
        color: #34D399;
        margin-top: 2px;
    }

    /* Card Lista Spese */
    .tx-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 14px 16px;
        margin-bottom: 10px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
    }
    .tx-title {
        font-weight: 700;
        font-size: 0.98rem;
        color: #0F172A;
    }
    .tx-meta {
        font-size: 0.8rem;
        color: #64748B;
        margin-top: 2px;
    }
    .tx-right {
        text-align: right;
    }
    .tx-price {
        font-weight: 800;
        font-size: 1.05rem;
        color: #0F172A;
    }
    .tx-half {
        font-size: 0.78rem;
        font-weight: 600;
        color: #059669;
    }

    /* Bottoni grandi e morbidi per iPhone */
    .stButton>button {
        width: 100%;
        border-radius: 14px;
        height: 3.2em;
        font-weight: 700;
        font-size: 0.95rem;
        border: none;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
        transition: transform 0.15s ease;
    }
    .stButton>button:active {
        transform: scale(0.98);
    }

    /* Tabs stile pillola */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #F1F5F9;
        padding: 6px;
        border-radius: 16px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 12px;
        padding: 10px 16px;
        font-weight: 600;
        color: #475569;
    }
    .stTabs [aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. HELPER PER DATE IN ITALIANO (Es. "2026-12" -> "Dicembre 2026")
# ==============================================================================
MESI_IT = {
    1: "Gennaio", 2: "Febbraio", 3: "Marzo", 4: "Aprile",
    5: "Maggio", 6: "Giugno", 7: "Luglio", 8: "Agosto",
    9: "Settembre", 10: "Ottobre", 11: "Novembre", 12: "Dicembre"
}

ICONA_CATEGORIA = {
    "Mutuo": "🏡",
    "Bollette": "⚡",
    "Ulteriori": "💳",
    "Intrattenimento": "🎬",
    "Manutenzione": "🛠️",
    "Polizze": "🛡️",
    "Viaggi": "✈️",
    "Matrimonio": "💍"
}

def format_mese_it(ym_str):
    try:
        y, m = map(int, str(ym_str).strip().split("-"))
        return f"{MESI_IT[m]} {y}"
    except Exception:
        return str(ym_str)

def genera_lista_mesi_selettore():
    oggi = date.today()
    mesi = []
    for delta in range(-12, 7):
        d = oggi + relativedelta(months=delta)
        ym = d.strftime("%Y-%m")
        mesi.append((ym, format_mese_it(ym)))
    return mesi

# ==============================================================================
# 3. LOGIN PULITO
# ==============================================================================
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if st.session_state.authenticated:
        return True

    st.markdown("<div style='height: 40px;'></div>", unsafe_allow_html=True)
    st.markdown("""
        <div style='text-align: center; margin-bottom: 24px;'>
            <div style='font-size: 3.5rem;'>🐶</div>
            <h1 style='margin: 0; font-weight: 800; color: #0F172A;'>Charlie</h1>
            <p style='color: #64748B; font-size: 1rem;'>Il tuo assistente per le spese di casa • 50 / 50</p>
        </div>
    """, unsafe_allow_html=True)

    pwd = st.text_input("Password", type="password", placeholder="Inserisci la password familiare...", label_visibility="collapsed")
    if st.button("Entra in Charlie →", type="primary"):
        correct_pwd = st.secrets.get("APP_PASSWORD", "charlie2026")
        if pwd == correct_pwd:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Password errata, riprova.")
    return False

if not check_password():
    st.stop()

# ==============================================================================
# 4. CONNESSIONE DATI (Google Sheets + Compatibilità totale con il tuo foglio)
# ==============================================================================
def get_gsheets_conn():
    try:
        if "connections" in st.secrets and "gsheets" in st.secrets["connections"]:
            return st.connection("gsheets", type=GSheetsConnection)
    except Exception:
        pass
    return None

conn = get_gsheets_conn()

DEFAULT_DB = pd.DataFrame([
    {"Voce": "Spesa C.Credito Mese", "Fornitore": "Varie", "Categoria": "Ulteriori", "Canone_Base": 4.00, "Ricorrente": True},
    {"Voce": "Mutuo", "Fornitore": "BPS", "Categoria": "Mutuo", "Canone_Base": 810.00, "Ricorrente": True},
    {"Voce": "Pul.Residence+Add.BPS", "Fornitore": "Interna", "Categoria": "Bollette", "Canone_Base": 15.00, "Ricorrente": True},
    {"Voce": "Serv.Autostradali", "Fornitore": "UnipolMove", "Categoria": "Bollette", "Canone_Base": 4.80, "Ricorrente": True},
    {"Voce": "Elettricità", "Fornitore": "Passuello", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Gas", "Fornitore": "Passuello", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Acqua", "Fornitore": "Piave Servizi", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Alimentari", "Fornitore": "Supermercato", "Categoria": "Ulteriori", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Immondizia", "Fornitore": "Savno", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Internet", "Fornitore": "Wind", "Categoria": "Bollette", "Canone_Base": 24.99, "Ricorrente": False},
    {"Voce": "iCloud", "Fornitore": "Apple", "Categoria": "Intrattenimento", "Canone_Base": 3.00, "Ricorrente": False},
    {"Voce": "Assicurazione Casa", "Fornitore": "BPS", "Categoria": "Polizze", "Canone_Base": 272.00, "Ricorrente": False},
    {"Voce": "Prime", "Fornitore": "Amazon", "Categoria": "Intrattenimento", "Canone_Base": 90.00, "Ricorrente": False},
    {"Voce": "Varie Casa", "Fornitore": "Varie", "Categoria": "Manutenzione", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Viaggi", "Fornitore": "Viaggi 3000", "Categoria": "Viaggi", "Canone_Base": 0.00, "Ricorrente": False},
])

def load_data():
    if conn is not None:
        try:
            df_mov = conn.read(worksheet="Movimenti", ttl=0).dropna(how="all")
            df_db = conn.read(worksheet="Database_Costi", ttl=0).dropna(how="all")
            for col in ["Canone_Base", "Addizionale", "Totale", "Tot_Persona"]:
                if col in df_mov.columns:
                    df_mov[col] = pd.to_numeric(df_mov[col], errors="coerce").fillna(0.0)
            for col in ["Mese_Spesa", "Mese_Versamento", "Note", "Chi_Paga", "Stato_Mese"]:
                if col in df_mov.columns:
                    df_mov[col] = df_mov[col].fillna("").astype(str)
            df_db["Canone_Base"] = pd.to_numeric(df_db["Canone_Base"], errors="coerce").fillna(0.0)
            return df_mov, df_db, True
        except Exception:
            pass

    if "df_local" not in st.session_state:
        st.session_state.df_local = pd.DataFrame([
            {"ID": 1, "Voce": "Mutuo", "Fornitore": "BPS", "Categoria": "Mutuo", "Chi_Paga": "Conto Comune BPS", "Note": "", "Canone_Base": 810.0, "Addizionale": 0.0, "Totale": 810.0, "Tot_Persona": 405.0, "Mese_Spesa": "2026-12", "Mese_Versamento": "2027-01", "Stato_Mese": "CHIUSO"},
        ])
    return st.session_state.df_local, DEFAULT_DB, False

def save_movimenti(df_updated):
    df_updated["Totale"] = (pd.to_numeric(df_updated["Canone_Base"], errors="coerce").fillna(0) +
                            pd.to_numeric(df_updated["Addizionale"], errors="coerce").fillna(0)).round(2)
    df_updated["Tot_Persona"] = (df_updated["Totale"] / 2.0).round(2)
    if conn is not None:
        conn.update(worksheet="Movimenti", data=df_updated)
    else:
        st.session_state.df_local = df_updated

df, df_db, is_cloud = load_data()
df_open = df[df["Stato_Mese"] == "APERTO"]
n_aperte = len(df_open)

# ==============================================================================
# 5. HEADER MINIMAL
# ==============================================================================
col_logo, col_badge = st.columns([3, 1])
with col_logo:
    st.markdown("<h2 style='margin:0; font-weight:800; color:#0F172A;'>🐶 Charlie</h2>", unsafe_allow_html=True)
with col_badge:
    st.markdown(
        f"<div style='text-align:right; padding-top:8px; font-size:0.78rem; color:#059669; font-weight:700;'>"
        f"{'● Online' if is_cloud else '● Locale'}</div>",
        unsafe_allow_html=True
    )

# ==============================================================================
# 6. NAVIGAZIONE A 3 SCHEDE SEMPLICI
# ==============================================================================
label_aggiungi = f"➕ Aggiungi ({n_aperte} da saldare)" if n_aperte > 0 else "➕ Aggiungi Spesa"
tab_home, tab_add, tab_stats = st.tabs(["🏠 Bonifico Mese", label_aggiungi, "📊 Analisi & Storico"])

# ==============================================================================
# TAB 1: RIEPILOGO & BONIFICO 50/50
# ==============================================================================
with tab_home:
    mesi_vers = sorted([m for m in df["Mese_Versamento"].unique() if str(m).strip() != ""], reverse=True)
    if not mesi_vers:
        mesi_vers = [(date.today() + relativedelta(months=1)).strftime("%Y-%m")]

    # Default sul mese successivo a oggi se presente, altrimenti il più recente
    mese_default = (date.today() + relativedelta(months=1)).strftime("%Y-%m")
    idx_default = mesi_vers.index(mese_default) if mese_default in mesi_vers else 0

    mese_scelto = st.selectbox(
        "Mese in cui saldare i conti:",
        options=mesi_vers,
        index=idx_default,
        format_func=format_mese_it
    )

    df_m = df[df["Mese_Versamento"] == mese_scelto].copy()
    totale_mese = df_m["Totale"].sum()
    quota_50 = totale_mese / 2.0

    # HERO CARD FINTECH
    st.markdown(f"""
    <div class="hero-card">
        <div class="hero-subtitle">Totale da coprire • {format_mese_it(mese_scelto)}</div>
        <div class="hero-amount">€ {totale_mese:,.2f}</div>
        <div class="split-grid">
            <div class="split-box">
                <div class="split-name">👨🏻 Quota Alberto (50%)</div>
                <div class="split-val">€ {quota_50:,.2f}</div>
            </div>
            <div class="split-box">
                <div class="split-name">👩🏻 Quota Sara (50%)</div>
                <div class="split-val">€ {quota_50:,.2f}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Dettaglio carte compatto
    speso_alberto = df_m[df_m["Chi_Paga"] == "Carta Alberto"]["Totale"].sum()
    speso_sara = df_m[df_m["Chi_Paga"] == "Carta Sara"]["Totale"].sum()
    speso_comune = df_m[df_m["Chi_Paga"] == "Conto Comune BPS"]["Totale"].sum()

    with st.expander("💳 Vedi dettaglio per Carta di Credito"):
        c1, c2, c3 = st.columns(3)
        c1.metric("Conto Comune", f"€ {speso_comune:,.2f}")
        c2.metric("Carta Alberto", f"€ {speso_alberto:,.2f}")
        c3.metric("Carta Sara", f"€ {speso_sara:,.2f}")
        if speso_alberto > 0 or speso_sara > 0:
            st.caption(
                f"Se le carte addebitano sui conti personali anziché sul conto comune: "
                f"**Alberto versa € {quota_50 - speso_alberto:,.2f}** • **Sara versa € {quota_50 - speso_sara:,.2f}**"
            )

    # Lista spese in formato Card moderna (molto più leggibile di una tabella su iPhone!)
    st.markdown(f"#### Spese incluse ({len(df_m)})")
    if df_m.empty:
        st.info("Nessuna spesa registrata per questo mese. Vai su **➕ Aggiungi Spesa** per iniziare!")
    else:
        for _, row in df_m.sort_values(by="Totale", ascending=False).iterrows():
            icona = ICONA_CATEGORIA.get(row["Categoria"], "💸")
            nota_txt = f" • {row['Note']}" if str(row["Note"]).strip() else ""
            st.markdown(f"""
            <div class="tx-card">
                <div>
                    <div class="tx-title">{icona} {row['Voce']}</div>
                    <div class="tx-meta">{row['Chi_Paga']} • Spesa di {format_mese_it(row['Mese_Spesa'])}{nota_txt}</div>
                </div>
                <div class="tx-right">
                    <div class="tx-price">€ {row['Totale']:,.2f}</div>
                    <div class="tx-half">€ {row['Tot_Persona']:,.2f} a testa</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

# ==============================================================================
# TAB 2: AGGIUNGI SPESA & BOLLETTE IN ATTESA (Super Intuitivo)
# ==============================================================================
with tab_add:
    # SEZIONE A: Se ci sono bollette aperte, le mostra subito in cima!
    if not df_open.empty:
        st.warning(f"⏳ Hai **{len(df_open)} bollette in attesa** di importo finale:")
        with st.container(border=True):
            opzioni_open = {
                row["ID"]: f"{row['Voce']} ({row['Fornitore']}) — competenza {format_mese_it(row['Mese_Spesa'])}"
                for _, row in df_open.iterrows()
            }
            id_bolletta = st.selectbox("Quale bolletta è arrivata?", list(opzioni_open.keys()), format_func=lambda x: opzioni_open[x])

            c_b1, c_b2 = st.columns(2)
            importo_b = c_b1.number_input("Importo bolletta (€)", min_value=0.0, step=5.0, format="%.2f")
            lista_mesi = genera_lista_mesi_selettore()
            dict_mesi = dict(lista_mesi)
            mese_attuale = date.today().strftime("%Y-%m")
            idx_m = [m[0] for m in lista_mesi].index(mese_attuale) if mese_attuale in dict_mesi else 0
            mese_saldo_b = c_b2.selectbox("In che mese la paghi?", list(dict_mesi.keys()), index=idx_m, format_func=lambda x: dict_mesi[x])

            if st.button("✅ Salva Importo Bolletta", type="primary"):
                idx = df[df["ID"] == id_bolletta].index[0]
                df.loc[idx, "Addizionale"] = importo_b
                df.loc[idx, "Mese_Versamento"] = mese_saldo_b
                df.loc[idx, "Stato_Mese"] = "CHIUSO"
                save_movimenti(df)
                st.success("Bolletta registrata e aggiunta al conteggio del mese!")
                st.rerun()
        st.divider()

    # SEZIONE B: Registra una nuova spesa in 3 secondi
    st.markdown("#### Nuova spesa o estratto conto")
    with st.container(border=True):
        voce_scelta = st.selectbox("1. Cosa hai pagato?", df_db["Voce"].tolist())
        riga_info = df_db[df_db["Voce"] == voce_scelta].iloc[0]
        importo_suggerito = float(riga_info["Canone_Base"])

        c1, c2 = st.columns(2)
        with c1:
            importo_tot = st.number_input(
                "2. Quanto hai speso in totale? (€)",
                min_value=0.0,
                value=importo_suggerito,
                step=5.0,
                format="%.2f"
            )
        with c2:
            chi_paga = st.selectbox("3. Con quale carta / conto?", [
                "Carta Alberto",
                "Carta Sara",
                "Conto Comune BPS"
            ])

        lista_mesi = genera_lista_mesi_selettore()
        dict_mesi = dict(lista_mesi)
        oggi = date.today()
        mese_corr_ym = oggi.strftime("%Y-%m")
        mese_succ_ym = (oggi + relativedelta(months=1)).strftime("%Y-%m")

        c3, c4 = st.columns(2)
        with c3:
            idx_spesa = [m[0] for m in lista_mesi].index(mese_corr_ym)
            mese_spesa = st.selectbox("Mese della spesa", list(dict_mesi.keys()), index=idx_spesa, format_func=lambda x: dict_mesi[x])
        with c4:
            idx_vers = [m[0] for m in lista_mesi].index(mese_succ_ym)
            mese_vers = st.selectbox("Mese in cui saldare (Carta)", list(dict_mesi.keys()), index=idx_vers, format_func=lambda x: dict_mesi[x])

        nota = st.text_input("Nota opzionale", placeholder="Es. Estratto conto Visa, Spesa Esselunga...")

        if st.button("💾 Registra Spesa", type="primary"):
            if importo_tot <= 0:
                st.error("Inserisci un importo maggiore di 0 €.")
            else:
                next_id = int(pd.to_numeric(df["ID"], errors="coerce").max() + 1) if not df.empty else 1
                # Mantiene compatibilità con Canone_Base + Addizionale del tuo foglio
                canone_b = importo_suggerito if importo_tot >= importo_suggerito else 0.0
                addiz = round(importo_tot - canone_b, 2)

                new_row = pd.DataFrame([{
                    "ID": next_id,
                    "Voce": voce_scelta,
                    "Fornitore": riga_info["Fornitore"],
                    "Categoria": riga_info["Categoria"],
                    "Chi_Paga": chi_paga,
                    "Note": nota,
                    "Canone_Base": canone_b,
                    "Addizionale": addiz,
                    "Totale": round(importo_tot, 2),
                    "Tot_Persona": round(importo_tot / 2.0, 2),
                    "Mese_Spesa": mese_spesa,
                    "Mese_Versamento": mese_vers,
                    "Stato_Mese": "CHIUSO"
                }])
                save_movimenti(pd.concat([df, new_row], ignore_index=True))
                st.success(f"Fatto! Aggiunti **€ {importo_tot:,.2f}** (€ {importo_tot/2:,.2f} a testa) per {format_mese_it(mese_vers)}.")
                st.rerun()

    # SEZIONE C: Automazione inizio mese
    with st.expander("⚡ Prepara le spese fisse di un nuovo mese (Mutuo, Bollette...)"):
        st.caption("Aggiunge in un clic Mutuo (810 €), Pulizia Residence (15 €), UnipolMove (4,80 €), Canone Carta (4 €) e mette in attesa Elettricità, Gas e Acqua.")
        lista_mesi = genera_lista_mesi_selettore()
        dict_mesi = dict(lista_mesi)
        idx_oggi = [m[0] for m in lista_mesi].index(date.today().strftime("%Y-%m"))
        mese_da_creare = st.selectbox("Scegli il mese da inizializzare:", list(dict_mesi.keys()), index=idx_oggi, format_func=lambda x: dict_mesi[x], key="init_m")

        if st.button("🚀 Crea Spese Fisse del Mese"):
            dt_s = datetime.strptime(mese_da_creare, "%Y-%m")
            dt_v = (dt_s + relativedelta(months=1)).strftime("%Y-%m")
            ric = df_db[df_db["Ricorrente"] == True]
            next_id = int(pd.to_numeric(df["ID"], errors="coerce").max() + 1) if not df.empty else 1
            rows = []
            for _, r in ric.iterrows():
                is_open = r["Voce"] in ["Elettricità", "Gas", "Acqua"]
                rows.append({
                    "ID": next_id,
                    "Voce": r["Voce"],
                    "Fornitore": r["Fornitore"],
                    "Categoria": r["Categoria"],
                    "Chi_Paga": "Conto Comune BPS",
                    "Note": "",
                    "Canone_Base": float(r["Canone_Base"]),
                    "Addizionale": 0.0,
                    "Totale": float(r["Canone_Base"]),
                    "Tot_Persona": round(float(r["Canone_Base"]) / 2.0, 2),
                    "Mese_Spesa": mese_da_creare,
                    "Mese_Versamento": "" if is_open else dt_v,
                    "Stato_Mese": "APERTO" if is_open else "CHIUSO"
                })
                next_id += 1
            save_movimenti(pd.concat([df, pd.DataFrame(rows)], ignore_index=True))
            st.success(f"Spese fisse create per {format_mese_it(mese_da_creare)}!")
            st.rerun()

# ==============================================================================
# TAB 3: ANALISI GRAFICA & MODIFICA STORICO
# ==============================================================================
with tab_stats:
    df_pos = df[df["Totale"] > 0].copy()
    if not df_pos.empty:
        st.markdown("#### Dove vanno le spese di casa")
        df_cat = df_pos.groupby("Categoria", as_index=False)["Totale"].sum().sort_values("Totale", ascending=False)
        fig_donut = px.pie(
            df_cat,
            values="Totale",
            names="Categoria",
            hole=0.55,
            color_discrete_sequence=["#0F172A", "#10B981", "#3B82F6", "#F59E0B", "#8B5CF6", "#EC4899"]
        )
        fig_donut.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=300)
        st.plotly_chart(fig_donut, use_container_width=True)

        st.markdown("#### Andamento ultimi 12 mesi")
        df_trend = df_pos.groupby("Mese_Spesa", as_index=False)["Totale"].sum().sort_values("Mese_Spesa").tail(12)
        df_trend["Mese_Label"] = df_trend["Mese_Spesa"].apply(format_mese_it)
        fig_bar = px.bar(
            df_trend,
            x="Mese_Label",
            y="Totale",
            color_discrete_sequence=["#10B981"]
        )
        fig_bar.update_layout(
            xaxis_title="",
            yaxis_title="Totale (€)",
            margin=dict(t=10, b=10, l=10, r=10),
            height=280
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with st.expander("✏️ Modifica o elimina movimenti inseriti"):
        df_edit = df.sort_values(by=["Mese_Spesa", "ID"], ascending=[False, False])[
            ["ID", "Mese_Spesa", "Mese_Versamento", "Voce", "Chi_Paga", "Totale", "Stato_Mese", "Note"]
        ]
        edited = st.data_editor(df_edit, num_rows="dynamic", use_container_width=True, hide_index=True)
        if st.button("💾 Salva Modifiche"):
            # Riallinea le colonne originali prima di salvare
            full_updated = df.set_index("ID")
            for _, r in edited.iterrows():
                rid = r["ID"]
                if rid in full_updated.index:
                    full_updated.loc[rid, "Mese_Spesa"] = r["Mese_Spesa"]
                    full_updated.loc[rid, "Mese_Versamento"] = r["Mese_Versamento"]
                    full_updated.loc[rid, "Voce"] = r["Voce"]
                    full_updated.loc[rid, "Chi_Paga"] = r["Chi_Paga"]
                    full_updated.loc[rid, "Addizionale"] = float(r["Totale"]) - float(full_updated.loc[rid, "Canone_Base"])
                    full_updated.loc[rid, "Stato_Mese"] = r["Stato_Mese"]
                    full_updated.loc[rid, "Note"] = r["Note"]
            full_updated = full_updated.loc[full_updated.index.intersection(edited["ID"])].reset_index()
            save_movimenti(full_updated)
            st.success("Modifiche salvate!")
            st.rerun()

    # Scarica Excel
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Movimenti")
    st.download_button(
        label="⬇️ Scarica Backup Excel",
        data=buf.getvalue(),
        file_name=f"Charlie_Spese_{date.today()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
