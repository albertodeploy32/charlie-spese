import sys
import unittest

import charlie_sheets as S
from tests import fakes

SECRETS = {"connections": {"gsheets": {"spreadsheet": "https://docs.google.com/spreadsheets/d/XYZ/edit", "type": "service_account",
                                       "client_email": "x@y.iam.gserviceaccount.com", "private_key": "-----BEGIN-----"}}}


class TestFogli(unittest.TestCase):
    def tearDown(self):
        sys.modules.pop("gspread", None)

    def apri(self, schede):
        sh = fakes.FakeSpreadsheet(schede)
        fakes.installa_fake_gspread(sh)
        return S.Fogli.da_secrets(SECRETS), sh

    def test_legge_come_dizionari(self):
        f, _ = self.apri({"Movimenti": fakes.foglio_da_righe(["ID", "Voce", "Mese_Spesa"], [[1, "Mutuo", "2026-12"], [2, "Gas", 46327]])})
        self.assertEqual(f.leggi("Movimenti"), [{"ID": 1, "Voce": "Mutuo", "Mese_Spesa": "2026-12"}, {"ID": 2, "Voce": "Gas", "Mese_Spesa": 46327}])

    def test_scrive_e_accorcia_senza_lasciare_avanzi(self):
        f, sh = self.apri({"Movimenti": fakes.foglio_da_righe(["ID", "Voce"], [[1, "A"], [2, "B"], [3, "C"], [4, "D"]])})
        f.scrivi("Movimenti", ["ID", "Voce"], [[1, "A"], [3, "C"]])                       # due righe in meno (eliminate)
        self.assertEqual(sh.schede["Movimenti"].get_all_values(), [["ID", "Voce"], [1, "A"], [3, "C"]])
        f.scrivi("Movimenti", ["ID", "Voce"], [[1, "A"], [3, "C"], [5, None]])
        self.assertEqual(sh.schede["Movimenti"].get_all_values()[-1], [5, ""])               # None -> cella vuota

    def test_scrive_una_tabella_piu_grande_della_griglia(self):
        f, sh = self.apri({"T": fakes.foglio_da_righe(["A"], [])})
        f.scrivi("T", ["A"], [[i] for i in range(100)])
        self.assertEqual(len(sh.schede["T"].get_all_values()), 101)
        self.assertGreaterEqual(sh.schede["T"].row_count, 101)

    def test_scheda_mancante(self):
        f, _ = self.apri({"Movimenti": [["ID"]]})
        with self.assertRaisesRegex(S.ErroreFoglio, "manca la scheda 'Database_Costi'"):
            f.leggi("Database_Costi")

    def test_secrets_mancanti_o_incompleti(self):
        fakes.installa_fake_gspread(fakes.FakeSpreadsheet())
        for secrets, frase in (({}, r"\[connections.gsheets\]"), ({"connections": {"gsheets": {"client_email": "a", "private_key": "b"}}}, "manca la riga spreadsheet"),
                               ({"connections": {"gsheets": {"spreadsheet": "u"}}}, "client_email")):
            with self.assertRaisesRegex(S.ErroreFoglio, frase):
                S.Fogli.da_secrets(secrets)

    def test_errori_di_google_spiegati(self):
        for errore, frase in ((RuntimeError("APIError: 403 The caller does not have permission"), "condiviso come Editor"),
                               (RuntimeError("SpreadsheetNotFound 404"), "Foglio non trovato"),
                               (RuntimeError("429 Quota exceeded"), "Troppe richieste")):
            fakes.installa_fake_gspread(errore=errore)
            with self.assertRaisesRegex(S.ErroreFoglio, frase):
                S.Fogli.da_secrets(SECRETS)

    def test_salvataggio_fallito_e_spiegato(self):
        f, sh = self.apri({"T": fakes.foglio_da_righe(["A"], [[1]])})
        sh.schede["T"].fail_update = True
        with self.assertRaisesRegex(S.ErroreFoglio, "Non riesco a salvare"):
            f.scrivi("T", ["A"], [[2]])

    def test_lettere_colonne(self):
        self.assertEqual([S._lettera(n) for n in (1, 13, 26, 27, 28)], ["A", "M", "Z", "AA", "AB"])


if __name__ == "__main__":
    unittest.main()
