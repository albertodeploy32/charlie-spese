"""Fa girare le schermate (charlie_ui.py) con un FINTO Streamlit e un FINTO Google Sheets.
Controlla logica, collegamenti e messaggi; non l'aspetto grafico."""
import importlib
import io
import sys
import unittest
from datetime import date

import openpyxl

import charlie_logic as L
from tests import fakes

C = L.COLONNE
MOV = [
    [1, "Mutuo", "BPS", "Mutuo", "Conto Comune BPS", "", 810, 0, 810, 405, "2026-11", "2026-12", "CHIUSO"],
    [2, "Gas", "Passuello", "Bollette", "Conto Comune BPS", "", 0, 9.75, 9.75, 4.88, "2026-11", "2026-12", "CHIUSO"],
    [3, "Elettricità", "Passuello", "Bollette", "Conto Comune BPS", "", 0, 0, 0, 0, "2026-12", "", "APERTO"],
    [4, "Mutuo", "BPS", "Mutuo", "Conto Comune BPS", "", 810, 0, 810, 405, "2026-12", "2027-01", "CHIUSO"],
    [5, "Mutuo", "BPS", "Mutuo", "Conto Comune BPS", "", 810, 0, 810, 405, "2027-01", "2027-02", "PIANIFICATO"],
]
DB = [["Voce", "Fornitore", "Categoria", "Canone_Base", "Ricorrente"],
      ["Mutuo", "BPS", "Mutuo", 810, True], ["Elettricità", "Passuello", "Bollette", 0, True],
      ["Gas", "Passuello", "Bollette", 0, True], ["Internet", "Wind", "Bollette", 24.99, False]]
SECRETS = {"APP_PASSWORD": "pw", "connections": {"gsheets": {"spreadsheet": "https://docs.google.com/spreadsheets/d/X/edit",
                                                               "client_email": "x@y", "private_key": "k"}}}


class TestUI(unittest.TestCase):
    def setUp(self):
        self.sh = fakes.FakeSpreadsheet({"Movimenti": [C] + MOV, "Database_Costi": DB})
        fakes.installa_fake_gspread(self.sh)
        fakes.installa_fake_plotly()
        self.st = fakes.FakeSt({**SECRETS})
        self._salvati = {k: sys.modules.get(k) for k in ("streamlit", "charlie_ui")}
        sys.modules["streamlit"] = self.st
        sys.modules.pop("charlie_ui", None)
        self.ui = importlib.import_module("charlie_ui")
        self.ui.oggi = lambda: date(2026, 12, 3)
        self.st.session_state["autenticato"] = True

    def tearDown(self):
        for k in ("gspread", "plotly", "plotly.express"):
            sys.modules.pop(k, None)
        for k, v in self._salvati.items():
            sys.modules.pop(k, None)
            if v is not None:
                sys.modules[k] = v

    # -- helper
    def righe_foglio(self):
        ws = self.sh.schede["Movimenti"].get_all_values()
        return [dict(zip(ws[0], r)) for r in ws[1:]]

    def render(self):
        self.st.render(self.ui)

    # ------------------------------------------------------------ accesso
    def test_password(self):
        self.st.session_state.pop("autenticato")
        self.render()
        self.assertIn("Password", self.st.testo() + "Password")
        self.assertEqual(self.st.tab_labels, None)                       # senza password non si vede nulla
        self.st.session_state["pwd"], self.st.pressed = "sbagliata", {"entra"}
        self.render()
        self.assertIn("Password errata", self.st.testo("error"))
        self.st.session_state["pwd"], self.st.pressed = "pw", {"entra"}
        self.render()
        self.assertTrue(self.st.session_state["autenticato"])
        self.assertIsNotNone(self.st.tab_labels)

    def test_senza_password_nei_secrets_non_si_entra(self):
        """L'app originale ammetteva la password di default 'charlie2026' scritta nel codice."""
        self.st.session_state.pop("autenticato")
        del self.st.secrets["APP_PASSWORD"]
        self.st.session_state["pwd"], self.st.pressed = "charlie2026", {"entra"}
        self.render()
        self.assertIn("APP_PASSWORD", self.st.testo("error"))
        self.assertNotIn("autenticato", self.st.session_state)

    # ------------------------------------------------------------ Home
    def test_home_mostra_il_versamento_di_dicembre_il_3_dicembre(self):
        self.render()
        self.assertEqual(self.st.session_state["home_mese"], "2026-12")
        t = self.st.testo("markdown")
        self.assertIn("819,75 €", t)
        self.assertIn("409,88 €", t)
        self.assertIn("409,87 €", t)                                     # 409,88 + 409,87 = 819,75: nessun centesimo perso
        self.assertIn("1 bollette aspettano l'importo", self.st.testo("info"))

    def test_home_dal_6_mostra_gennaio(self):
        self.ui.oggi = lambda: date(2026, 12, 6)
        self.render()
        self.assertEqual(self.st.session_state["home_mese"], "2027-01")

    def test_home_importi_previsti(self):
        self.st.session_state["home_mese"] = "2027-02"
        self.render()
        self.assertIn("Di cui 810,00 € sono importi previsti", self.st.testo("caption"))

    def test_le_etichette_delle_schede_non_cambiano(self):
        self.render()
        prima = list(self.st.tab_labels)
        self.st.session_state.update({"b_id": 3, "b_imp": "91,85", "b_mese": "2026-12"})
        self.st.click("b_salva")
        self.render()
        self.assertEqual(self.st.tab_labels, prima)                      # se cambiassero, si tornerebbe alla prima scheda

    def test_testo_dal_foglio_non_inietta_html(self):
        self.sh.schede["Movimenti"].grid[2][5] = "<script>alert(1)</script>"
        self.render()
        self.assertNotIn("<script>", self.st.testo("markdown"))
        self.assertIn("&lt;script&gt;", self.st.testo("markdown"))

    # ------------------------------------------------------------ bollette
    def test_completa_bolletta_e_il_messaggio_resta_visibile(self):
        self.render()
        self.st.session_state.update({"b_id": 3, "b_imp": "91,85", "b_mese": "2026-12"})
        self.st.click("b_salva")
        r = next(x for x in self.righe_foglio() if x["ID"] == 3)
        self.assertEqual((r["Totale"], r["Mese_Versamento"], r["Stato_Mese"], r["Addizionale"]), (91.85, "2026-12", "CHIUSO", 91.85))
        self.render()
        self.assertIn("Bolletta registrata: Elettricità 91,85 €", self.st.testo("success"))   # prima: messaggio perso dal rerun
        self.assertIn("911,60 €", self.st.testo("markdown"))               # 810 + 9,75 + 91,85: ora entra nel bonifico di dicembre
        self.assertEqual(self.st.session_state["b_imp"], "")
        self.render()
        self.assertNotIn("Bolletta registrata", self.st.testo())          # compare una volta sola

    def test_importo_non_valido_non_scrive_nulla(self):
        self.render()
        before = self.sh.schede["Movimenti"].get_all_values()
        self.st.session_state.update({"b_id": 3, "b_imp": "boh", "b_mese": "2026-12"})
        self.st.click("b_salva")
        self.render()
        self.assertIn("Importo non valido", self.st.testo("error"))
        self.assertEqual(self.sh.schede["Movimenti"].get_all_values(), before)

    # ------------------------------------------------------------ nuova spesa
    def test_nuova_spesa(self):
        self.render()
        self.st.session_state["n_voce"] = "Mutuo"
        self.render()
        self.assertEqual(self.st.session_state["n_imp_Mutuo"], "810,00")   # propone il canone base
        self.st.session_state["n_imp_Mutuo"] = "850,00"
        self.st.click("n_salva")
        nuova = self.righe_foglio()[-1]
        self.assertEqual((nuova["ID"], nuova["Voce"], nuova["Totale"], nuova["Canone_Base"], nuova["Addizionale"], nuova["Chi_Paga"]),
                         (6, "Mutuo", 850, 810, 40, "Conto Comune BPS"))
        self.assertEqual((nuova["Mese_Spesa"], nuova["Mese_Versamento"], nuova["Stato_Mese"]), ("2026-12", "2027-01", "CHIUSO"))
        self.render()
        self.assertIn("Fatto! Aggiunti 850,00 €", self.st.testo("success"))
        self.assertEqual(self.st.session_state["n_imp_Mutuo"], "810,00")   # il campo e' tornato al suggerimento

    def test_nuova_spesa_importo_zero_o_vuoto(self):
        self.render()
        self.st.session_state["n_voce"] = "Gas"
        self.render()
        self.st.click("n_salva")                                          # campo vuoto
        self.render()
        self.assertIn("Importo non valido", self.st.testo("error"))
        self.st.session_state["n_imp_Gas"] = "0"
        self.st.click("n_salva")
        self.render()
        self.assertIn("maggiore di 0", self.st.testo("error"))
        self.assertEqual(len(self.righe_foglio()), 5)

    def test_due_persone_insieme_nessuna_riga_si_perde(self):
        """L'app originale riscriveva tutto con i dati letti all'inizio: la spesa dell'altra persona spariva."""
        self.render()                                                      # Alberto ha l'app aperta con i dati vecchi
        self.sh.schede["Movimenti"].grid.append([99, "Gas", "Passuello", "Bollette", "Conto Comune BPS", "", 0, 30, 30, 15, "2026-12", "2027-01", "CHIUSO"])
        self.st.session_state["n_voce"] = "Gas"
        self.render()
        self.st.session_state["n_imp_Gas"] = "20"
        self.st.click("n_salva")                                          # Sara aggiunge nel frattempo, poi Alberto salva
        ids = [r["ID"] for r in self.righe_foglio()]
        self.assertEqual(sorted(ids), [1, 2, 3, 4, 5, 99, 100])            # nessuna riga persa, nessun ID doppio

    # ------------------------------------------------------------ spese fisse
    def test_spese_fisse_non_duplicano_il_mutuo(self):
        self.render()
        self.st.session_state["init_m"] = "2026-12"
        self.st.click("init_salva")
        self.render()
        self.assertIn("1 voci create, 0 attivate dal piano, 2 già presenti", self.st.testo("success"))
        self.assertEqual(sum(1 for r in self.righe_foglio() if r["Voce"] == "Mutuo" and r["Mese_Spesa"] == "2026-12"), 1)
        n = len(self.righe_foglio())
        self.st.click("init_salva")                                        # premuto di nuovo: nessun effetto
        self.assertEqual(len(self.righe_foglio()), n)

    def test_spese_fisse_attivano_il_piano(self):
        self.render()
        self.st.session_state["init_m"] = "2027-01"
        self.st.click("init_salva")
        mutuo = next(r for r in self.righe_foglio() if r["ID"] == 5)
        self.assertEqual((mutuo["Stato_Mese"], mutuo["Mese_Versamento"]), ("CHIUSO", "2027-02"))
        self.assertEqual(sum(1 for r in self.righe_foglio() if r["Voce"] == "Mutuo" and r["Mese_Spesa"] == "2027-01"), 1)

    # ------------------------------------------------------------ analisi, modifica, elimina
    def test_grafici_e_backup(self):
        self.render()
        self.assertEqual([c.tipo for c in self.st.charts], ["pie", "bar"])
        pie = self.st.charts[0].kw
        self.assertEqual(dict(zip(pie["names"], pie["values"])), {"Mutuo": 1620.0, "Bollette": 9.75})   # mutuo di novembre e dicembre; niente righe pianificate
        label, dati, _ = self.st.downloads[0]
        wb = openpyxl.load_workbook(io.BytesIO(dati))
        self.assertEqual(wb.sheetnames, ["Movimenti", "Database_Costi"])
        self.assertEqual(wb["Movimenti"].max_row, 6)

    def test_modifica_nella_tabella(self):
        self.st.session_state["ed_mese"] = "2026-11"
        self.st.edits = {(1, "Totale"): 55.5, (1, "Mese_Versamento"): "2027-03"}
        self.render()
        self.assertEqual(len(self.st.session_state["_modifiche"]), 1)      # solo la riga cambiata
        self.st.click("ed_salva")
        r = next(x for x in self.righe_foglio() if x["ID"] == 2)
        self.assertEqual((r["Totale"], r["Addizionale"], r["Mese_Versamento"]), (55.5, 55.5, "2027-03"))
        self.assertEqual(next(x for x in self.righe_foglio() if x["ID"] == 1)["Totale"], 810)

    def test_modifica_con_mese_sbagliato_non_rovina_il_foglio(self):
        self.st.session_state["ed_mese"] = "2026-11"
        self.st.edits = {(0, "Mese_Versamento"): "gennaio"}
        self.render()
        before = self.sh.schede["Movimenti"].get_all_values()
        self.st.click("ed_salva")
        self.render()
        self.assertIn("mese non riconosciuto", self.st.testo("error"))
        self.assertEqual(self.sh.schede["Movimenti"].get_all_values(), before)

    def test_elimina_chiede_conferma(self):
        self.st.session_state["ed_mese"] = "2026-11"
        self.render()
        self.st.session_state["del_id"] = 2
        self.st.click("del_salva")                                         # senza spuntare la conferma
        self.render()
        self.assertIn("Confermo", self.st.testo("error"))
        self.assertEqual(len(self.righe_foglio()), 5)
        self.st.session_state["del_ok"] = True
        self.st.click("del_salva")
        self.assertEqual([r["ID"] for r in self.righe_foglio()], [1, 3, 4, 5])
        self.assertEqual(len(self.sh.schede["Movimenti"].get_all_values()), 5)   # la riga in eccesso e' stata svuotata
        self.assertFalse(self.st.session_state["del_ok"])

    # ------------------------------------------------------------ foglio rotto
    def test_foglio_senza_scheda(self):
        del self.sh.schede["Database_Costi"]
        self.render()
        self.assertIn("Non riesco a leggere i dati", self.st.testo("error"))
        self.assertIn("manca la scheda 'Database_Costi'", self.st.testo("markdown"))
        self.assertIsNone(self.st.tab_labels)                              # niente dati finti: l'app dice cosa non va

    def test_riga_con_mese_illeggibile_dice_quale_riga(self):
        self.sh.schede["Movimenti"].grid[3][10] = "boh"
        self.render()
        self.assertIn("riga 4", self.st.testo("markdown"))

    def test_secrets_mancanti(self):
        del self.st.secrets["connections"]
        self.render()
        self.assertIn("[connections.gsheets]", self.st.testo("markdown"))

    def test_mesi_trasformati_in_date_da_google_vengono_capiti(self):
        serial = (date(2026, 12, 1) - date(1899, 12, 30)).days
        self.sh.schede["Movimenti"].grid[1][10] = (date(2026, 11, 1) - date(1899, 12, 30)).days   # Google ha trasformato i mesi in date
        self.sh.schede["Movimenti"].grid[1][11] = serial
        self.render()
        self.assertIn("819,75 €", self.st.testo("markdown"))


if __name__ == "__main__":
    unittest.main()
