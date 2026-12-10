# Homework 5 – MergeList per Joinable Table Search (PyLucene)

Dato un insieme di valori (la colonna query), trovare le k colonne del dataset con l'intersezione
più grande, usando MergeList su un indice inverso Apache Lucene (PyLucene).

## Setup (una volta sola, ~30 minuti + download immagine ~550 MB compressi)

Requisiti: Docker Desktop avviato, VS Code con le estensioni **Dev Containers** e (solo Windows) **WSL**, entrambe di Microsoft.

### Windows (percorso testato)

1. PowerShell **come amministratore**: `wsl --install -d Ubuntu`, poi crea utente e password Linux.
2. PowerShell: `wsl --set-default Ubuntu`
3. Docker Desktop → **Settings → WSL integration** → attiva **Ubuntu** → **Apply**.
4. Nel **terminale Ubuntu**:
   ```bash
   cd ~
   git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git
   cd homework-5-Lucene
   code .
   ```
5. In basso a sinistra in VS Code deve comparire **`WSL: Ubuntu`**. Nel terminale di VS Code, `docker version` deve mostrare sia *Client* sia *Server*.
6. `F1` → **Dev Containers: Reopen in Container**. Il primo avvio scarica l'immagine (può richiedere parecchi minuti).
7. Alla fine deve comparire `Smoke test OK`. Per rilanciarlo: `python -m src.smoke_test`

**Non** clonare in `C:\...`: il container è più lento e i tempi degli esperimenti risulterebbero falsati.

### Mac

L'immagine di PyLucene esiste sia per Mac Apple Silicon (M1/M2/M3/M4) sia per Intel: gira nativa, senza emulazione.

1. **Docker Desktop per Mac**: scarica la versione giusta per il tuo chip (menu Apple → *Informazioni su questo Mac* → *Chip*: "Apple M…" = Apple Silicon, "Intel" = Intel). Avvialo e aspetta *Engine running* in basso a sinistra.
2. **Memoria di Docker**: Docker Desktop → **Settings → Resources** → *Memory* almeno **6 GB**, poi **Apply & restart**. La JVM di Lucene è configurata per usare fino a 4 GB (`maxheap` in `src/lucene_env.py`). Con un Mac da 8 GB di RAM metti 4 GB in Docker e cambia `maxheap` in `"2g"`.
3. **Git**: nel Terminale digita `git --version`. Se macOS propone di installare gli *Strumenti da riga di comando*, accetta.
4. **VS Code**: installa l'estensione **Dev Containers** (Microsoft). Per avere il comando `code` nel Terminale: in VS Code `Cmd+Shift+P` → *Shell Command: Install 'code' command in PATH*.
5. Nel **Terminale**:
   ```bash
   mkdir -p ~/progetti && cd ~/progetti
   git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git
   cd homework-5-Lucene
   code .
   ```
   Evita *Scrivania* e *Documenti* se sono sincronizzati con iCloud: la sincronizzazione dei file dell'indice rallenta tutto.
6. `Cmd+Shift+P` → **Dev Containers: Reopen in Container**. Al primo avvio scarica l'immagine.
7. Alla fine deve comparire `Smoke test OK`. Per rilanciarlo: `python -m src.smoke_test`

Se `git push` chiede la password: GitHub non accetta quella dell'account. Serve un *Personal access token* (GitHub → Settings → Developer settings), che il Portachiavi di macOS ricorda dopo il primo uso.

### Linux

`git clone https://github.com/ant-ciuffreda/homework-5-Lucene.git` → apri la cartella in VS Code → `F1` → **Dev Containers: Reopen in Container** → `Smoke test OK`.

### Problemi già incontrati

| Sintomo | Causa | Soluzione |
|---|---|---|
| Bloccato su "Connecting Dev Container", nel log `wsl -d docker-desktop` e `No space left on device` | Progetto aperto da Windows: VS Code usa la distribuzione interna di Docker, che è piccolissima | Seguire il percorso Windows qui sopra (Ubuntu + `code .` dal terminale Ubuntu) |
| Avviso "The host 'wsl.localhost' was not found in the list of allowed hosts" | Cartella aperta da Windows come percorso di rete | **Cancel** → installare l'estensione WSL → riaprire con `code .` dal terminale Ubuntu |
| `docker version` dentro Ubuntu non mostra *Server* | Integrazione WSL non attiva | Docker Desktop → Settings → WSL integration → Ubuntu |
| (Mac) Il container si chiude o Python viene terminato durante l'indicizzazione | Poca memoria assegnata a Docker | Settings → Resources → Memory ≥ 6 GB, oppure `maxheap="2g"` |

**Piano B senza installare niente:** sulla pagina GitHub del repo, **Code → Codespaces → Create codespace on main**. Usa lo stesso `.devcontainer` nel cloud (quota gratuita personale).

Tutti i comandi si lanciano **dalla radice del repo, dentro il container**, con `python -m ...`.

## Struttura

| Percorso | Contenuto | Responsabile |
|---|---|---|
| `src/lucene_env.py` | avvio unico della JVM | B |
| `src/loader.py` | lettura tabelle + normalizzazione | A |
| `src/indexer.py` | costruzione indice Lucene | B |
| `src/mergelist.py` | algoritmo MergeList | B |
| `src/bruteforce.py` | oracolo senza Lucene | C |
| `data/test/` | tabelle costruite a mano + `expected.json` | C |
| `data/raw/` | dataset Mentor "tables" (non va su Git) | A |
| `notebooks/` | statistiche sul dataset | A |
| `experiments/` | script degli esperimenti → `results/*.csv` | C (+ B per indicizzazione) |
| `demo/` | demo live (Streamlit, porta 8501) | C |

## Ruoli, scadenze e presentazione

Il piano giorno per giorno è in **[MILESTONES.md](MILESTONES.md)**.

| Ordine in presentazione | Ruolo | Persona |
|---|---|---|
| 1 | A – Dati (introduzione + dataset) | Matteo |
| 2 | B – Lucene (algoritmo + sfide tecniche) | Antonio |
| 3 | C – Valutazione (esperimenti + demo) | Elena |

## Regole del gruppo

- Un branch per persona, merge su `main` tramite Pull Request.
- I **contratti** in `loader.py`, `mergelist.py`, `bruteforce.py` non si cambiano senza avvisare tutti.
- Ogni script che usa Lucene chiama `lucene_env.init()` prima degli import `org.apache.lucene...`.

## Contratto di MergeList (confermato da B e C, 7/12)

- `merge_list(reader, query_values, k, exclude_table=None) -> list[Result]`, in `src/mergelist.py`
- ordinamento `sort_key` = overlap decrescente, poi `col_id` crescente **confrontato come stringa** (`"t#10" < "t#2"`);
  `brute_force` usa la stessa chiave
- le colonne con overlap 0 non vengono mai restituite
- `query_values` va passato già normalizzato con `loader.normalize_value`
- per gli esperimenti: `merge_list_with_stats(...)` restituisce anche le misure del costo; `open_index(dir)` apre il reader una volta sola
  (`n_tie_candidates` = candidati a pari merito sulla soglia della top-k; `n_stored_read` ≤ k)

```bash
python -m src.indexer --input data/raw/tables_10k.jsonl          # indice in indexes/tables_10k + riga in results/index_metrics.csv
python -m src.mergelist --index-dir indexes/tables_10k rome milan turin
```

## Dataset

Scaricare `tables.tar.gz` dal GitLab del progetto Mentor (solo la cartella *tables*) e metterlo in `data/raw/`.
Contiene un unico file `tables.json` da 15,3 GB in formato **JSON Lines** (una tabella per riga).
Il formato dettagliato e le trappole osservate sono descritti in cima a `src/loader.py`.

**Non estrarre l'archivio.** Per sviluppare si usa un campione delle prime 10.000 tabelle
(terminale Ubuntu o Mac, dentro `data/raw/`):

```bash
tar xzOf tables.tar.gz | head -n 10000 > tables_10k.jsonl
```

Il messaggio `Broken pipe` o `Cannot write` di `tar` è normale. Il dataset completo si usa
solo per le statistiche finali e gli esperimenti, leggendolo direttamente dal `.tar.gz`.

| File | Tabelle | Uso |
|---|---|---|
| `tables_10k.jsonl` | 10.000 | Sviluppo e debug quotidiano |
| `tables_100k.jsonl` | 100.000 | Prove intermedie + esperimento di scalabilità |
| `tables.tar.gz` | ~550.000 | Statistiche ed esperimenti finali |

```bash
tar xzOf tables.tar.gz | head -n 100000 > tables_100k.jsonl
```

**Attenzione:** i campioni sono le *prime* N tabelle del file, non un campione casuale.
Nessuna statistica da presentare va calcolata sui campioni.

## Decisioni (aggiornate l'8/12: descrivono il codice su `main`)

Ogni decisione indica il file che la applica. Per cambiarne una: proposta nel gruppo, poi modifica del file **e** di questa sezione.

### Lettura e pulizia dei valori — A, `src/loader.py`
- **Identificativo della tabella:** `_id["$oid"]`; colonna = `"<table_id>#<indice della colonna>"`.
- **Testo della cella:** `cleanedText` (mai `innerHTML`: valori uguali avrebbero HTML diverso).
- **Intestazioni:** le celle con `isHeader = true` o `type = "HEADER"` sono escluse dai valori, in qualunque riga;
  nome della colonna = prima cella di intestazione dall'alto (vuoto se non c'è).
- **Normalizzazione**, in quest'ordine: Unicode NFKC → minuscole → rimozione delle dimensioni delle icone di Wikipedia
  (`23x15px`, `20px`: "23x15px France" e "France" diventano lo stesso valore) → spazi interni compattati → strip.
- **Valori scartati:**
  - senza nemmeno una lettera o una cifra (`●`, `?`, trattini);
  - nulli: `""`, `—`, `–`, `-`, `--`, `null`, `none`, `nan`, `n/a`, `unknown`, `tbd`, `tba`;
  - numerici, come nel paper JOSIE: interi e decimali con segno, separatori delle migliaia, `%` finale.
    Restano valori testuali date (`12/05/1990`), punteggi (`3-1`), valute (`$5`), unità (`5 km`).
- **Valori ripetuti** nella stessa colonna: conta il valore distinto (ogni colonna è un insieme).
- **Effetto misurato sul dataset completo:** 14,1% delle colonne (346.965 su 2.469.387) resta senza valori e non viene indicizzato.

### Indice — B, `src/indexer.py`
- 1 documento Lucene = 1 colonna; ogni valore distinto è un termine del campo `val` (`StringField`: match esatto, nessun analyzer).
- Colonne vuote scartate; valori oltre 32.766 byte scartati (limite di Lucene; sul dataset reale: 0).
- `forceMerge(1)` alla fine: un solo segmento, tempi di MergeList più stabili.
- `col_id` anche come doc values ordinati (`SortedDocValuesField`): MergeList ordina i pareggi con l'ordinale
  (stesso ordine della stringa) e legge i campi memorizzati solo per i k risultati (PR #8: top-k identiche,
  −38/40% di tempo sul completo, indice +3%). Un indice costruito prima di PR #8 funziona ma va ricostruito per il guadagno.

### MergeList — B e C, `src/mergelist.py` e `src/bruteforce.py`
- Contratto e ordinamento: vedi la sezione "Contratto di MergeList" qui sopra
  (overlap decrescente, poi `col_id` crescente confrontato come stringa; overlap 0 mai restituito; la query va passata già normalizzata).
- Negli esperimenti la tabella della query viene esclusa dai risultati (`exclude_table`), altrimenti vincerebbe sempre se stessa.

### Verifica e misure — C e B
- **Correttezza:** 11 tabelle costruite a mano (`data/test/`, 17 colonne, 17 casi in `casi.md`), 13 query con risultato
  calcolato a mano (`expected.json`) e 136 combinazioni confrontate con il brute force (`tests/test_correctness.py`).
- **Campioni:** `tables_10k` e `tables_100k` sono le *prime* N tabelle, non un campione casuale: servono per sviluppo
  e scalabilità, **nessuna statistica da presentare si calcola sui campioni** (il 10k non è rappresentativo).
- **Tempi:** mediana di più ripetizioni nella stessa sessione (tra sessioni diverse i tempi variano fino a 2×);
  metriche di indicizzazione in `results/index_metrics.csv`.
- **k negli esperimenti:** li sceglie C in `experiments/` (proposta iniziale: 1, 5, 10, 20).
