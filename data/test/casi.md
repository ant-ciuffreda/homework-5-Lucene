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
| 13 | Celle mancanti (celle unite) | una colonna con meno celle delle altre si legge senza errori e senza spostare i valori in un'altra colonna |
| 14 | Stesso valore in due colonne della stessa tabella | sono due colonne distinte: compaiono entrambe nei risultati, ognuna con il suo overlap |
| 15 | Icone-bandiera di Wikipedia ("23x15px France") | la dimensione "NNxNNpx" viene tolta: resta "france"; "23x15px roma" e "23x16px roma" diventano lo stesso valore |
| 16 | Valori fatti solo di simboli ("●", "● ●", "?") | scartati |
| 17 | Nulli aggiuntivi ("unknown", "tbd", "tba") | scartati come gli altri nulli |