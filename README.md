# Homework 5 – MergeList per Joinable Table Search (PyLucene)

Dato un insieme di valori (la colonna query), trovare le k colonne del dataset con l'intersezione
più grande, usando MergeList su un indice inverso Apache Lucene (PyLucene).

## Setup (una volta sola, ~15 minuti + download immagine ~1,4 GB)

1. In VS Code installate l'estensione **Dev Containers** (Microsoft).
2. **Solo Windows:** clonate il repository *dentro WSL2* (es. `~/progetti/hw5` nel terminale Ubuntu),
   non in `C:\...`. Dal filesystem Windows i container leggono e scrivono molto più lentamente,
   e i tempi misurati negli esperimenti sarebbero falsati.
3. `git clone <url>` → apri la cartella in VS Code → `F1` → **Dev Containers: Reopen in Container**.
4. Al primo avvio parte da solo lo smoke test. Deve stampare `Smoke test OK`.
   Per rilanciarlo: `python -m src.smoke_test`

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
| 1 | A – Dati (introduzione + dataset) | _da assegnare_ |
| 2 | B – Lucene (algoritmo + sfide tecniche) | Antonio |
| 3 | C – Valutazione (esperimenti + demo) | _da assegnare_ |

## Regole del gruppo

- Un branch per persona, merge su `main` tramite Pull Request.
- I **contratti** in `loader.py`, `mergelist.py`, `bruteforce.py` non si cambiano senza avvisare tutti.
- Ogni script che usa Lucene chiama `lucene_env.init()` prima degli import `org.apache.lucene...`.

## Decisioni (da compilare il primo giorno)

- Normalizzazione: minuscole? strip? Unicode NFKC? → _..._
- Valori considerati nulli: → _..._
- Valori numerici: tenuti / scartati → _..._
- Intestazioni: la prima riga è sempre l'header? → _..._
- k usati negli esperimenti: → _..._
