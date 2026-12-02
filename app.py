import streamlit as st
from streamlit_gsheets import GSheetsConnection
import pandas as pd
import plotly.express as px
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import io

# ==============================================================================
# 1. CONFIGURAZIONE PAGINA (Ottimizzata per Mac e iPhone PWA)
# ==============================================================================
st.set_page_config(
    page_title="Charlie | Spese Famiglia",
    page_icon="🐶",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1100px;
    }
    .stButton>button {
        width: 100%;
        border-radius: 10px;
        height: 3.1em;
        font-weight: 600;
        transition: all 0.2s ease;
    }
    div[data-testid="stMetric"] {
        background-color: #F4F6F5;
        border-radius: 12px;
        padding: 14px 16px;
        border-left: 5px solid #1B5E20;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. AUTENTICAZIONE FAMILIARE
# ==============================================================================
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if st.session_state.authenticated:
        return True

    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        st.title("🐶 Charlie")
        st.subheader("Gestione Spese Famiglia • Alberto & Sara")
        pwd = st.text_input("Inserisci la password di accesso", type="password")
        if st.button("Accedi a Charlie", type="primary"):
            correct_pwd = st.secrets.get("APP_PASSWORD", "charlie2026")
            if pwd == correct_pwd:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Password non corretta. Riprova.")
    return False

if not check_password():
    st.stop()

# ==============================================================================
# 3. CONNESSIONE GOOGLE SHEETS (Salvataggio permanente su Cloud)
# ==============================================================================
def get_gsheets_conn():
    try:
        if "connections" in st.secrets and "gsheets" in st.secrets["connections"]:
            return st.connection("gsheets", type=GSheetsConnection)
    except Exception:
        pass
    return None

conn = get_gsheets_conn()

DEFAULT_DB_COSTI = pd.DataFrame([
    {"Voce": "Spesa C.Credito Mese", "Fornitore": "Varie", "Categoria": "Ulteriori", "Canone_Base": 4.00, "Ricorrente": True},
    {"Voce": "Mutuo", "Fornitore": "BPS", "Categoria": "Mutuo", "Canone_Base": 810.00, "Ricorrente": True},
    {"Voce": "Pul.Residence+Add.BPS", "Fornitore": "Interna", "Categoria": "Bollette", "Canone_Base": 15.00, "Ricorrente": True},
    {"Voce": "Serv.Autostradali", "Fornitore": "UnipolMove", "Categoria": "Bollette", "Canone_Base": 4.80, "Ricorrente": True},
    {"Voce": "Elettricità", "Fornitore": "Passuello", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Gas", "Fornitore": "Passuello", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Acqua", "Fornitore": "Piave Servizi", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Bonifici/Prelievi", "Fornitore": "BPS", "Categoria": "Ulteriori", "Canone_Base": 0.00, "Ricorrente": True},
    {"Voce": "Alimentari", "Fornitore": "Supermercato", "Categoria": "Ulteriori", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Immondizia", "Fornitore": "Savno", "Categoria": "Bollette", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Internet", "Fornitore": "Wind", "Categoria": "Bollette", "Canone_Base": 24.99, "Ricorrente": False},
    {"Voce": "iCloud", "Fornitore": "Apple", "Categoria": "Intrattenimento", "Canone_Base": 3.00, "Ricorrente": False},
    {"Voce": "Assicurazione Casa", "Fornitore": "BPS", "Categoria": "Polizze", "Canone_Base": 272.00, "Ricorrente": False},
    {"Voce": "Prime", "Fornitore": "Amazon", "Categoria": "Intrattenimento", "Canone_Base": 90.00, "Ricorrente": False},
    {"Voce": "Varie Casa", "Fornitore": "Varie", "Categoria": "Manutenzione", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Viaggi", "Fornitore": "Viaggi 3000", "Categoria": "Viaggi", "Canone_Base": 0.00, "Ricorrente": False},
    {"Voce": "Manutenzione", "Fornitore": "Silvia Saccol", "Categoria": "Manutenzione", "Canone_Base": 0.00, "Ricorrente": False},
])

def load_data():
    if conn is not None:
        try:
            df_mov = conn.read(worksheet="Movimenti", ttl=0)
            df_db = conn.read(worksheet="Database_Costi", ttl=0)
            df_mov = df_mov.dropna(how="all")
            df_db = df_db.dropna(how="all")
            for col in ["Canone_Base", "Addizionale", "Totale", "Tot_Persona"]:
                if col in df_mov.columns:
                    df_mov[col] = pd.to_numeric(df_mov[col], errors="coerce").fillna(0.0)
            for col in ["Mese_Spesa", "Mese_Versamento", "Note", "Chi_Paga", "Stato_Mese"]:
                if col in df_mov.columns:
                    df_mov[col] = df_mov[col].fillna("").astype(str)
            df_db["Canone_Base"] = pd.to_numeric(df_db["Canone_Base"], errors="coerce").fillna(0.0)
            return df_mov, df_db, True
        except Exception as e:
            st.warning(f"Connessione Google Sheets in attesa di configurazione ({e}). Uso memoria temporanea.")

    if "df_spese_local" not in st.session_state:
        st.session_state.df_spese_local = pd.DataFrame([
            {"ID": 1, "Voce": "Mutuo", "Fornitore": "BPS", "Categoria": "Mutuo", "Chi_Paga": "Conto Comune BPS", "Note": "", "Canone_Base": 810.0, "Addizionale": 0.0, "Totale": 810.0, "Tot_Persona": 405.0, "Mese_Spesa": "2026-12", "Mese_Versamento": "2027-01", "Stato_Mese": "CHIUSO"},
            {"ID": 2, "Voce": "Spesa C.Credito Mese", "Fornitore": "Varie", "Categoria": "Ulteriori", "Chi_Paga": "Carta Alberto", "Note": "Spese Dicembre", "Canone_Base": 4.0, "Addizionale": 450.0, "Totale": 454.0, "Tot_Persona": 227.0, "Mese_Spesa": "2026-12", "Mese_Versamento": "2027-01", "Stato_Mese": "CHIUSO"},
            {"ID": 3, "Voce": "Spesa C.Credito Mese", "Fornitore": "Varie", "Categoria": "Ulteriori", "Chi_Paga": "Carta Sara", "Note": "Spese Dicembre", "Canone_Base": 0.0, "Addizionale": 380.0, "Totale": 380.0, "Tot_Persona": 190.0, "Mese_Spesa": "2026-12", "Mese_Versamento": "2027-01", "Stato_Mese": "CHIUSO"},
        ])
    if "df_db_local" not in st.session_state:
        st.session_state.df_db_local = DEFAULT_DB_COSTI.copy()
    return st.session_state.df_spese_local, st.session_state.df_db_local, False

def save_movimenti(df_updated):
    df_updated["Totale"] = (pd.to_numeric(df_updated["Canone_Base"], errors="coerce").fillna(0) +
                            pd.to_numeric(df_updated["Addizionale"], errors="coerce").fillna(0)).round(2)
    df_updated["Tot_Persona"] = (df_updated["Totale"] / 2.0).round(2)
    if conn is not None:
        conn.update(worksheet="Movimenti", data=df_updated)
    else:
        st.session_state.df_spese_local = df_updated

def save_db_costi(df_db_updated):
    if conn is not None:
        conn.update(worksheet="Database_Costi", data=df_db_updated)
    else:
        st.session_state.df_db_local = df_db_updated

df, df_db, is_cloud = load_data()

# ==============================================================================
# 4. INTESTAZIONE CHARLIE
# ==============================================================================
col_h1, col_h2 = st.columns([3, 1])
with col_h1:
    st.title("🐶 Charlie")
    st.caption("Il assistente di famiglia per la gestione spese 50/50 • Alberto & Sara")
with col_h2:
    if is_cloud:
        st.success("☁️ Google Sheets Sincronizzato")
    else:
        st.info("💾 Modalità Locale (Collega Secrets per Cloud)")

tab_bonifico, tab_nuova, tab_aperte, tab_analisi, tab_impostazioni = st.tabs([
    "💰 Bonifico Mese (50%)",
    "➕ Registra Spesa",
    "⏳ Bollette Aperte",
    "📊 Storico & Database",
    "⚙️ Voci & Backup"
])

# ==============================================================================
# TAB 1: CALCOLO BONIFICO MENSILE (50/50)
# ==============================================================================
with tab_bonifico:
    mesi_vers = sorted([m for m in df["Mese_Versamento"].unique() if str(m).strip() != ""], reverse=True)
    if not mesi_vers:
        mesi_vers = [(date.today() + relativedelta(months=1)).strftime("%Y-%m")]

    c_sel, c_stat = st.columns([1, 2])
    with c_sel:
        mese_scelto = st.selectbox("📅 Mese di Versamento (Saldo sul Conto Comune)", mesi_vers)

    df_m = df[df["Mese_Versamento"] == mese_scelto].copy()
    totale_uscita = df_m["Totale"].sum()
    quota_50 = totale_uscita / 2.0

    speso_alberto = df_m[df_m["Chi_Paga"] == "Carta Alberto"]["Totale"].sum()
    speso_sara = df_m[df_m["Chi_Paga"] == "Carta Sara"]["Totale"].sum()
    speso_comune = df_m[df_m["Chi_Paga"] == "Conto Comune BPS"]["Totale"].sum()

    st.subheader(f"Quadro Versamenti per {mese_scelto}")
    k1, k2, k3 = st.columns(3)
    k1.metric("Totale da Coprire", f"€ {totale_uscita:,.2f}")
    k2.metric("Quota Alberto (50%)", f"€ {quota_50:,.2f}")
    k3.metric("Quota Sara (50%)", f"€ {quota_50:,.2f}")

    with st.expander("💳 Dettaglio Carte di Credito & Conguaglio", expanded=True):
        st.write(f"• **Addebiti diretti su Conto Comune BPS** (Mutuo, Bollette, Carte cointestate): **€ {speso_comune:,.2f}**")
        st.write(f"• **Spese registrate su Carta Alberto**: **€ {speso_alberto:,.2f}**")
        st.write(f"• **Spese registrate su Carta Sara**: **€ {speso_sara:,.2f}**")
        st.divider()
        st.caption("Se le carte di credito addebitano direttamente sul Conto Comune BPS, entrambi bonificate esattamente la **Quota 50%** qui sopra. Se invece addebitano sui vostri conti personali, ecco il bonifico netto per pareggiare:")
        b1, b2 = st.columns(2)
        b1.metric("Bonifico Netto Alberto (se addebito personale)", f"€ {quota_50 - speso_alberto:,.2f}")
        b2.metric("Bonifico Netto Sara (se addebito personale)", f"€ {quota_50 - speso_sara:,.2f}")

    st.markdown(f"### 📋 Dettaglio Voci incluse nel versamento di {mese_scelto}")
    if not df_m.empty:
        st.dataframe(
            df_m[["Mese_Spesa", "Voce", "Fornitore", "Chi_Paga", "Totale", "Tot_Persona", "Note"]],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Nessuna spesa assegnata a questo mese di versamento.")

# ==============================================================================
# TAB 2: REGISTRA NUOVA SPESA / ESTRATTO CONTO (Mobile-Friendly)
# ==============================================================================
with tab_nuova:
    st.subheader("➕ Aggiungi una spesa o movimento carta")

    voce_sel = st.selectbox("Seleziona Voce (dal Database Costi)", df_db["Voce"].tolist())
    info_voce = df_db[df_db["Voce"] == voce_sel].iloc[0]

    with st.form("nuova_spesa_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            chi_paga = st.selectbox("Metodo / Carta utilizzata", [
                "Carta Alberto",
                "Carta Sara",
                "Conto Comune BPS"
            ])
            oggi = date.today()
            mese_spesa_in = st.text_input("Mese Spesa (YYYY-MM)", value=oggi.strftime("%Y-%m"))
            stato_in = st.selectbox("Stato Voce", ["CHIUSO", "APERTO"])

        with col2:
            canone_in = st.number_input("Canone Base (€)", value=float(info_voce["Canone_Base"]), step=1.0, format="%.2f")
            addizionale_in = st.number_input("Addizionale / Importo Spesa (€)", value=0.0, step=1.0, format="%.2f")
            mese_succ = (oggi + relativedelta(months=1)).strftime("%Y-%m")
            mese_vers_in = st.text_input(
                "Mese Versamento (YYYY-MM)",
                value=mese_succ if stato_in == "CHIUSO" else ""
            )

        note_in = st.text_input("Note (es. Supermercato, Ristorante, Bolletta bimestrale)")

        if st.form_submit_button("💾 Salva in Charlie", type="primary"):
            tot = round(canone_in + addizionale_in, 2)
            next_id = int(pd.to_numeric(df["ID"], errors="coerce").max() + 1) if not df.empty else 1
            new_row = pd.DataFrame([{
                "ID": next_id,
                "Voce": voce_sel,
                "Fornitore": info_voce["Fornitore"],
                "Categoria": info_voce["Categoria"],
                "Chi_Paga": chi_paga,
                "Note": note_in,
                "Canone_Base": canone_in,
                "Addizionale": addizionale_in,
                "Totale": tot,
                "Tot_Persona": round(tot / 2.0, 2),
                "Mese_Spesa": mese_spesa_in,
                "Mese_Versamento": mese_vers_in if stato_in == "CHIUSO" else "",
                "Stato_Mese": stato_in
            }])
            df_updated = pd.concat([df, new_row], ignore_index=True)
            save_movimenti(df_updated)
            st.success(f"🐶 Charlie ha salvato: **{voce_sel}** (€ {tot:,.2f} → € {tot/2:,.2f} a testa)!")
            st.rerun()

    st.divider()
    st.markdown("#### ⚡ Inizializza Nuovo Mese (Ricorrenze Fisse + Utenze Aperte)")
    c_g1, c_g2 = st.columns([2, 1])
    mese_init = c_g1.text_input("Mese da generare (YYYY-MM)", value=date.today().strftime("%Y-%m"))
    with c_g2:
        st.write("")
        st.write("")
        if st.button("🚀 Genera Ricorrenze"):
            dt_s = datetime.strptime(mese_init, "%Y-%m")
            dt_v = (dt_s + relativedelta(months=1)).strftime("%Y-%m")
            ric = df_db[df_db["Ricorrente"] == True]
            next_id = int(pd.to_numeric(df["ID"], errors="coerce").max() + 1) if not df.empty else 1
            rows = []
            for _, r in ric.iterrows():
                is_open = r["Voce"] in ["Elettricità", "Gas", "Acqua", "Bonifici/Prelievi"]
                rows.append({
                    "ID": next_id,
                    "Voce": r["Voce"],
                    "Fornitore": r["Fornitore"],
                    "Categoria": r["Categoria"],
                    "Chi_Paga": "Conto Comune BPS",
                    "Note": "Ricorrenza mensile",
                    "Canone_Base": float(r["Canone_Base"]),
                    "Addizionale": 0.0,
                    "Totale": float(r["Canone_Base"]),
                    "Tot_Persona": round(float(r["Canone_Base"]) / 2.0, 2),
                    "Mese_Spesa": mese_init,
                    "Mese_Versamento": "" if is_open else dt_v,
                    "Stato_Mese": "APERTO" if is_open else "CHIUSO"
                })
                next_id += 1
            df_updated = pd.concat([df, pd.DataFrame(rows)], ignore_index=True)
            save_movimenti(df_updated)
            st.success(f"Generate {len(rows)} voci per {mese_init}!")
            st.rerun()

# ==============================================================================
# TAB 3: BOLLETTE APERTE (Stato_Mese == APERTO)
# ==============================================================================
with tab_aperte:
    st.subheader("⏳ Bollette e Voci in stato APERTO")
    df_open = df[df["Stato_Mese"] == "APERTO"]

    if df_open.empty:
        st.success("🎉 Nessuna bolletta in sospeso! Tutti i mesi sono chiusi.")
    else:
        st.dataframe(df_open[["ID", "Mese_Spesa", "Voce", "Fornitore", "Note"]], use_container_width=True, hide_index=True)

        st.markdown("#### Chiudi una voce aperta")
        id_sel = st.selectbox("Seleziona ID da chiudere", df_open["ID"].tolist())
        row_open = df[df["ID"] == id_sel].iloc[0]
        st.info(f"Stai chiudendo **{row_open['Voce']} ({row_open['Fornitore']})** di competenza **{row_open['Mese_Spesa']}**")

        ca1, ca2 = st.columns(2)
        imp_bolletta = ca1.number_input("Importo Bolletta (€)", min_value=0.0, step=1.0, format="%.2f")
        mese_v_bolletta = ca2.text_input("Mese Versamento effettivo (YYYY-MM)", value=date.today().strftime("%Y-%m"))

        if st.button("✅ Chiudi e Assegna al Versamento", type="primary"):
            idx = df[df["ID"] == id_sel].index[0]
            df.loc[idx, "Addizionale"] = imp_bolletta
            df.loc[idx, "Mese_Versamento"] = mese_v_bolletta
            df.loc[idx, "Stato_Mese"] = "CHIUSO"
            save_movimenti(df)
            st.success("Voce chiusa e contabilizzata nel bonifico!")
            st.rerun()

# ==============================================================================
# TAB 4: STORICO & MODIFICA TABELLA
# ==============================================================================
with tab_analisi:
    st.subheader("📊 Analisi Spese e Database Completo")
    df_pos = df[df["Totale"] > 0]
    if not df_pos.empty:
        g1, g2 = st.columns(2)
        with g1:
            fig1 = px.pie(df_pos.groupby("Categoria", as_index=False)["Totale"].sum(),
                          values="Totale", names="Categoria", title="Ripartizione per Categoria", hole=0.4)
            st.plotly_chart(fig1, use_container_width=True)
        with g2:
            df_recent = df_pos.groupby("Mese_Spesa", as_index=False)["Totale"].sum().tail(18)
            fig2 = px.bar(df_recent, x="Mese_Spesa", y="Totale", title="Andamento Ultimi 18 Mesi")
            st.plotly_chart(fig2, use_container_width=True)

    st.markdown("### 🗂️ Tabella Movimenti (Modificabile direttamente)")
    df_sorted = df.sort_values(by=["Mese_Spesa", "ID"], ascending=[False, False])
    edited = st.data_editor(df_sorted, num_rows="dynamic", use_container_width=True, hide_index=True)
    if st.button("💾 Salva Modifiche Tabella", type="primary"):
        save_movimenti(edited.sort_values(by="ID"))
        st.success("Database aggiornato su Cloud!")
        st.rerun()

# ==============================================================================
# TAB 5: DATABASE VOCI & BACKUP EXCEL
# ==============================================================================
with tab_impostazioni:
    st.subheader("⚙️ Gestione Database Costi (Voci Predefinite)")
    edited_db = st.data_editor(df_db, num_rows="dynamic", use_container_width=True, hide_index=True)
    if st.button("💾 Salva Database Costi"):
        save_db_costi(edited_db)
        st.success("Database Costi aggiornato!")
        st.rerun()

    st.divider()
    st.subheader("📤 Esporta Backup Completo Excel")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Movimenti")
        df_db.to_excel(writer, index=False, sheet_name="Database_Costi")
    st.download_button(
        label="⬇️ Scarica Backup Charlie (.xlsx)",
        data=buf.getvalue(),
        file_name=f"Charlie_Backup_{date.today()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
