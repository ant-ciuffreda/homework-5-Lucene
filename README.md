# Homework 5 – MergeList per Joinable Table Search (PyLucene)

Dato un insieme di valori (la colonna query), il progetto individua le $k$ colonne del dataset con l'intersezione più ampia tramite l'algoritmo **MergeList** su un indice inverso **Apache Lucene** (tramite **PyLucene**).

## Setup dell'ambiente

Il setup richiede circa 30 minuti (più il download dell'immagine del container, circa 550 MB compressi).
Requisiti: **Docker Desktop** avviato, **VS Code** con l'estensione **Dev Containers** (Microsoft) e, su Windows, l'estensione **WSL** (Microsoft).

### Windows

1. Apri **PowerShell come amministratore** ed esegui:
   ```powershell
   wsl --install -d Ubuntu
   ```
   Completa la creazione di utente e password Linux.
2. Imposta Ubuntu come distribuzione predefinita:
   ```powershell
   wsl --set-default Ubuntu
   ```
3. In **Docker Desktop**, vai su **Settings → WSL integration**, abilita **Ubuntu** e clicca su **Apply**.
4. Dal **terminale Ubuntu**, clona la repository e apri il progetto in VS Code:
   ```bash
   cd ~
   git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git
   cd homework-5-Lucene
   code .
   ```
5. In VS Code verifica che in basso a sinistra sia indicato **`WSL: Ubuntu`** e che nel terminale integrato `docker version` mostri sia *Client* sia *Server*.
6. Premi `F1` e seleziona **Dev Containers: Reopen in Container**. Il primo avvio scaricherà l'immagine del container e potrà richiedere diversi minuti.
7. Al termine del build deve comparire `Smoke test OK`. Per rieseguirlo in seguito:
   ```bash
   python -m src.smoke_test
   ```

> **Nota:** non clonare la repository in `C:\...`: l'accesso al filesystem Windows dal container è più lento e può alterare i tempi di esecuzione degli esperimenti.

### macOS

L'immagine di PyLucene è disponibile nativamente sia per architetture Apple Silicon (M1/M2/M3/M4) sia per Intel, senza emulazione.

1. Installa **Docker Desktop per Mac** per la tua architettura (*menu Apple → Informazioni su questo Mac → Chip*), avvialo e attendi lo stato *Engine running*.
2. In **Docker Desktop**, vai su **Settings → Resources** e imposta **Memory** ad almeno **6 GB**, poi clicca su **Apply & restart**. La JVM di Lucene è configurata fino a 4 GB (`maxheap` in `src/lucene_env.py`); su macchine con 8 GB di RAM complessivi imposta 4 GB su Docker e modifica `maxheap` in `"2g"`.
3. Verifica la presenza di Git con `git --version` nel Terminale (se richiesto da macOS, installa gli *Strumenti da riga di comando*).
4. Installa **VS Code** e l'estensione **Dev Containers**. Per abilitare il comando `code` nel Terminale, in VS Code premi `Cmd+Shift+P` ed esegui *Shell Command: Install 'code' command in PATH*.
5. Nel **Terminale**, clona il progetto e aprilo in VS Code:
   ```bash
   mkdir -p ~/progetti && cd ~/progetti
   git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git
   cd homework-5-Lucene
   code .
   ```
   Evita *Scrivania* e *Documenti* se sincronizzati con iCloud, poiché la sincronizzazione dei file dell'indice rallenta le operazioni.
6. Premi `Cmd+Shift+P` e seleziona **Dev Containers: Reopen in Container**.
7. Alla fine deve comparire `Smoke test OK`. Per rilanciarlo:
   ```bash
   python -m src.smoke_test
   ```

*(Nota: per `git push` su GitHub tramite HTTPS è necessario un Personal Access Token configurato in GitHub → Settings → Developer settings, salvabile nel Portachiavi macOS).*

### Linux

```bash
git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git
cd homework-5-Lucene
code .
```

Poi in VS Code premi `F1` → **Dev Containers: Reopen in Container** e attendi il messaggio `Smoke test OK`.

### Alternativa via GitHub Codespaces

Se non vuoi installare l'ambiente in locale, sulla pagina GitHub della repository clicca su **Code → Codespaces → Create codespace on main**: verrà avviato lo stesso ambiente definito in `.devcontainer` nel cloud.

### Risoluzione dei problemi comuni

| Sintomo | Causa probabile | Soluzione |
|---|---|---|
| Blocco su "Connecting Dev Container" con `wsl -d docker-desktop` e `No space left on device` nel log | Progetto aperto da Windows usando la distribuzione interna di Docker | Seguire la procedura Windows da terminale Ubuntu con `code .` |
| Avviso *"The host 'wsl.localhost' was not found in the list of allowed hosts"* | Cartella aperta da Windows come percorso di rete | Clicca **Cancel**, installa l'estensione **WSL** in VS Code e riapri con `code .` da Ubuntu |
| `docker version` dentro Ubuntu non mostra *Server* | Integrazione WSL non attiva in Docker Desktop | Docker Desktop → **Settings → WSL integration** → attiva **Ubuntu** |
| (macOS) Container chiuso o processo Python terminato durante l'indicizzazione | Memoria insufficiente assegnata a Docker | Imposta **Memory ≥ 6 GB** in Docker Desktop oppure riduci `maxheap` a `"2g"` |

Tutti i comandi si lanciano **dalla radice della repository, dentro il container**, usando `python -m ...`.

## Struttura del progetto

| Percorso | Contenuto |
|---|---|
| `src/lucene_env.py` | Inizializzazione singola della JVM per PyLucene (`lucene_env.init()`) |
| `src/loader.py` | Lettura delle tabelle, estrazione intestazioni/celle e normalizzazione dei valori |
| `src/indexer.py` | Costruzione dell'indice inverso Apache Lucene e salvataggio metriche di indicizzazione |
| `src/mergelist.py` | Implementazione dell'algoritmo MergeList, apertura del reader e statistiche di esecuzione |
| `src/bruteforce.py` | Baseline / oracolo esaustivo senza indice Lucene per confronto e verifica |
| `data/test/` | Tabelle costruite manualmente, casi di test (`casi.md`) e risultati attesi (`expected.json`) |
| `data/raw/` | File del dataset Mentor (esclusi dal controllo versione Git) |
| `notebooks/` | Notebook per l'analisi statistica esplorativa del dataset |
| `experiments/` | Script per l'esecuzione degli esperimenti e salvataggio dei risultati in `results/*.csv` |
| `demo/` | Applicazione dimostrativa interattiva in Streamlit (porta `8501`) |

## Dataset

Scaricare l'archivio `tables.tar.gz` dal GitLab del progetto Mentor (cartella *tables*) e inserirlo in `data/raw/`. L'archivio contiene un unico file `tables.json` (circa 15,3 GB) in formato **JSON Lines** (una tabella per riga). Ulteriori dettagli sul formato sono documentati in `src/loader.py`.

**Non estrarre l'archivio completo su disco.** Per lo sviluppo e le prove intermedie è possibile estrarre un prefisso di tabelle direttamente dallo stream compresso (da terminale Linux/macOS/WSL in `data/raw/`):

```bash
tar xzOf tables.tar.gz | head -n 10000 > tables_10k.jsonl
```

*(Eventuali messaggi `Broken pipe` o `Cannot write` di `tar` dopo `head` sono attesi).*

| File | Tabelle | Scopo |
|---|---|---|
| `tables_10k.jsonl` | 10.000 | Sviluppo e debug rapido |
| `tables_100k.jsonl` | 100.000 | Test intermedi e analisi di scalabilità |
| `tables.tar.gz` | ~550.000 | Statistiche complete ed esperimenti finali (letto direttamente in streaming) |

```bash
tar xzOf tables.tar.gz | head -n 100000 > tables_100k.jsonl
```

> **Avvertenza:** `tables_10k.jsonl` e `tables_100k.jsonl` contengono le *prime* $N$ tabelle del file e non un campione casuale; le statistiche finali del dataset vanno calcolate sull'intero archivio `tables.tar.gz`.

## Esecuzione base

Esempio di creazione di un indice su `tables_10k.jsonl` (output in `indexes/tables_10k` e riga aggiunta a `results/index_metrics.csv`) ed esecuzione di una query con `MergeList`:

```bash
python -m src.indexer --input data/raw/tables_10k.jsonl
python -m src.mergelist --index-dir indexes/tables_10k rome milan turin
```

## Specifiche tecniche e regole di implementazione

- **Inizializzazione JVM:** ogni modulo/script che utilizza Lucene deve invocare `lucene_env.init()` prima di importare classi `org.apache.lucene...`.
- **Pulizia e normalizzazione (`src/loader.py`):**
  - Identificativo tabella: `_id["$oid"]`; identificativo colonna: `"<table_id>#<indice_colonna>"`.
  - Testo cella: campo `cleanedText` (evitando `innerHTML`).
  - Intestazioni: le celle con `isHeader = true` o `type = "HEADER"` sono escluse dai valori in qualunque riga; il nome colonna corrisponde alla prima cella di intestazione dall'alto (se presente).
  - Ordine di normalizzazione: Unicode NFKC → minuscole → rimozione dimensioni icone Wikipedia (es. `23x15px`, `20px`) → compattazione spazi interni → `strip()`.
  - Valori scartati: stringhe prive di lettere o cifre; valori nulli/placeholder (`""`, `—`, `–`, `-`, `--`, `null`, `none`, `nan`, `n/a`, `unknown`, `tbd`, `tba`); valori numerici secondo la logica del paper JOSIE (interi e decimali con segno, separatori delle migliaia, `%` finale), mantenendo valori testuali come date (`12/05/1990`), punteggi (`3-1`), valute (`$5`), unità (`5 km`).
  - Insieme per colonna: i valori ripetuti nella stessa colonna vengono deduplicati (ciascuna colonna è un insieme di termini distinti). Sul dataset completo, il 14,1% delle colonne (346.965 su 2.469.387) resta senza valori e non viene indicizzato.
- **Indicizzazione Lucene (`src/indexer.py`):**
  - Un documento Lucene corrisponde a una colonna non vuota; ogni valore distinto è indicizzato nel campo `val` come `StringField` (match esatto, nessun analyzer).
  - Valori oltre il limite di 32.766 byte di Lucene vengono scartati (0 occorrenze riscontrate sul dataset completo).
  - Esecuzione di `forceMerge(1)` al termine per consolidare l'indice in un singolo segmento.
  - Campo `col_id` memorizzato e indicizzato anche come `SortedDocValuesField` per ordinare i pareggi tramite ordinale e leggere i campi memorizzati solo per i $k$ risultati finali.
- **Contratto di MergeList e confronto (`src/mergelist.py`, `src/bruteforce.py`):**
  - Firma principale: `merge_list(reader, query_values, k, exclude_table=None) -> list[Result]`.
  - Criterio di ordinamento (`sort_key`): overlap decrescente, poi `col_id` crescente **confrontato come stringa** (es. `"t#10" < "t#2"`). `brute_force` adotta lo stesso criterio.
  - Colonne con overlap 0 non vengono mai restituite; `query_values` deve essere già normalizzato tramite `loader.normalize_value`.
  - Per gli esperimenti: `open_index(dir)` apre il reader una sola volta e `merge_list_with_stats(...)` espone le metriche di costo (inclusi `n_tie_candidates` e `n_stored_read <= k`). Negli esperimenti si imposta `exclude_table` per escludere la tabella di provenienza della query.
- **Verifica e misurazioni:**
  - Correttezza verificata su 11 tabelle manuali in `data/test/` (17 colonne, 17 casi in `casi.md`, 13 query con esito atteso in `expected.json`) e 136 confronti con `brute_force` in `tests/test_correctness.py`.
  - I tempi di esecuzione vanno riportati come mediana di più ripetizioni nella stessa sessione (poiché tra sessioni diverse possono variare fino a $2\times$), registrando le metriche di indicizzazione in `results/index_metrics.csv` e i valori di $k$ scelti per gli esperimenti in `experiments/`.
