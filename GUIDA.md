# Charlie v2: guida all'aggiornamento

## Cosa cambia rispetto alla versione precedente
| Prima | Ora |
|---|---|
| "Crea Spese Fisse" aggiungeva righe anche se esistevano gia' (Mutuo doppio) | non duplica; attiva le righe "PIANIFICATO" del mese |
| Se Google non rispondeva, mostrava dati finti in modalita' "Locale" | mostra un errore che spiega cosa controllare |
| Messaggio di conferma cancellato subito; dopo ogni salvataggio si tornava alla prima scheda | il messaggio resta visibile; le schede restano dove sono |
| Mese iniziale sempre "il prossimo" | fino al 5 del mese il versamento in corso, poi il successivo |
| Ogni salvataggio riscriveva tutto con i dati letti all'inizio | rilegge i dati freschi prima di scrivere (nessuna riga dell'altra persona si perde) |
| Password di default "charlie2026" nel codice | la password va messa nei Secrets, altrimenti non si entra |
| Importi con campo numerico (problemi con la virgola) | campo di testo: "91,85" funziona |
| Scelta "Carta Alberto / Carta Sara" (non vi riguarda: nessuno anticipa) | rimossa; si registra sempre "Conto Comune BPS" |
| Tabella di modifica con ID modificabile e righe nuove ignorate | tabella per mese + eliminazione con conferma |

## Passi
1. **Privacy del repository**: su GitHub, Settings > General > fondo pagina "Change visibility" > **Private**.
   Il vecchio repository conteneva il file Excel con tutte le vostre spese.
2. **Carica i file nuovi**: Add file > Upload files: `app.py`, `charlie_logic.py`, `charlie_sheets.py`, `charlie_ui.py`,
   `requirements.txt`, `.gitignore` (e, se vuoi, la cartella `tests`). Conferma con "Commit changes".
   Poi elimina dal repository `Charlie_Database_GoogleSheets.xlsx` (apri il file > menu "..." > Delete file).
3. **Secrets** (Streamlit > la tua app > Manage app > Settings > Secrets): vedi `.streamlit/secrets.toml.example`.
   Servono `APP_PASSWORD` e la sezione `[connections.gsheets]` con l'indirizzo del foglio e i campi del JSON dell'account di servizio.
4. **Foglio Google**: le schede devono chiamarsi esattamente `Movimenti` e `Database_Costi`, e il foglio deve essere
   condiviso come **Editor** con l'email `client_email` dell'account di servizio.
5. **Riavvia**: Manage app > menu "..." > Reboot app. Al primo avvio reinstalla le librerie (qualche minuto).
6. **Prova**: entra con la password; la scheda "Bonifico Mese" deve mostrare il mese giusto.
