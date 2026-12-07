# Casi difficili del dataset di test (ruolo C)

| # | Caso | Comportamento atteso |
|---|---|---|
| 1 | Maiuscole e spazi | "ROMA", "  roma " e "roma" sono lo stesso valore |
| 2 | Valori ripetuti nella stessa colonna | contano una volta sola |
| 3 | Valori nulli ("", "—", "-", "null", "none", "nan", "n/a") | scartati, non coincidono tra loro |
| 4 | Valori numerici | scartati |
| 5 | Nessun valore in comune | la colonna non compare nei risultati |
| 6 | Pareggi | a parità di overlap vince il col_id più piccolo (confronto tra stringhe) |
| 7 | Auto-match | le colonne della tabella query sono escluse |
| 8 | Intestazioni fuori dalla riga 0 | non contano come valori |
| 9 | Colonna vuota dopo la pulizia | non compare mai nei risultati |
| 10 | Unicode (NFKC) | "Ｒｏｍａ" diventa "roma"; gli accenti restano ("città" ≠ "citta") |
| 11 | k maggiore dei risultati disponibili | restituisce solo le colonne con overlap > 0 |
| 12 | Query vuota dopo la pulizia | risultato vuoto, nessun errore |