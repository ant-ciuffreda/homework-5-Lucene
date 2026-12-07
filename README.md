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

## Decisioni (da confermare in riunione)

Proposte basate sul campione reale:

- Normalizzazione: minuscole + strip + Unicode NFKC → _..._
- Valori nulli: `""`, `—`, `-`, `null`, `none`, `nan`, `n/a` → _..._
- Valori numerici: scartati, come nel paper JOSIE (join privi di significato) → _..._
  (effetto misurato con la bozza del loader: il 13,6% delle colonne resta senza valori e non viene indicizzato)
- Intestazioni: le celle `isHeader=true` (anche fuori dalla riga 0) sono escluse dai valori;
  nome colonna = prima cella header dall'alto → _..._
- Identificativo tabella: `_id["$oid"]` → _..._
- k usati negli esperimenti: 1, 5, 10, 20 → _..._
