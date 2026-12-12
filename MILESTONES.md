# Milestone – Homework 5 (obiettivo: tutto pronto sabato 12/12, consegna domenica 13/12 entro le 18:00)

> Stato aggiornato a sabato 12/12 (main = `8472289`). M0–M3 completate da tutti; M4 quasi completa; M5 in corso.

## Ruoli e ordine della presentazione

Gruppo: **Antonio, Matteo, Elena**. Ognuno presenta **solo** ciò che ha costruito, in un blocco unico. Il microfono passa due volte.

| Ordine | Ruolo | Costruisce | Presenta | Durata |
|---|---|---|---|---|
| 1 | **A – Dati** | `loader.py`, notebook statistiche, template delle slide | Introduzione al problema (Joinable Table Search, perché le tabelle) + caratteristiche del dataset "tables" | ~6 min |
| 2 | **B – Lucene** (Antonio) | `lucene_env.py`, `indexer.py`, `mergelist.py` | Algoritmo MergeList, struttura dell'indice Lucene, sfide tecniche e metodologiche | ~7 min |
| 3 | **C – Valutazione** | dataset di test, `bruteforce.py`, test, esperimenti, demo | Valutazione sperimentale (obiettivi e metriche di ogni esperimento) + demo live | ~7 min |

Carico di lavoro: ognuno ha una fase pesante. **B** lun–mer (cammino critico), **A** lun–gio (statistiche sull'intero dataset), **C** mer–ven (esperimenti e demo).

---

## M0 – Setup e decisioni · sab 5 → lun 7 (riunione lunedì)

**Fatto quando:** tutti e tre hanno `Smoke test OK`, il repository è su GitHub, i ruoli A/C sono assegnati, la sezione "Decisioni" del README è compilata.

- **A**
  - [x] Scaricare `tables.tar.gz` in `data/raw/` e creare i campioni `tables_10k.jsonl` e `tables_100k.jsonl` (comandi nel README)
  - [x] Formato del dataset ispezionato e documentato in cima a `src/loader.py` (fatto da B su un campione)
  - [x] ~~Scrivere al professore~~: deciso in gruppo che non serve
- **B**
  - [x] Creare il repository GitHub dallo zip e fare il push
  - [x] Verificare il Dev Container (Windows + WSL Ubuntu: `Smoke test OK`) e documentare il setup nel README
  - [x] Invitare Matteo ed Elena come collaboratori
  - [x] Aiutare A e C se lo smoke test fallisce
  - [x] (anticipo di M1) `indexer.py` + `tests/test_indexer.py` su colonne di prova scritte in memoria
- **C**
  - [x] Elencare i casi da coprire nel dataset di test: pareggi, valori duplicati nella colonna, nulli, maiuscole/minuscole, nessun overlap, auto-match con la tabella query
- **Tutti – riunione di 1 ora lunedì**
  - [x] Assegnare i ruoli A e C tra Matteo ed Elena: A = Matteo, C = Elena
  - [x] Confermare le proposte della sezione "Decisioni" del README
  - [x] Confermare i contratti delle funzioni (`Column`, `Result`, firme di `merge_list` / `brute_force`)

## M1 – Componenti di base · lun 7 → mar 8

**Fatto quando:** l'indice del dataset completo viene costruito senza errori e `brute_force` passa i test sul dataset a mano.

- **A**
  - [x] `loader.py` funzionante su `tables_10k.jsonl`, sul `.tar.gz` completo (streaming) e su `data/test/` (le tabelle di test usano **lo stesso formato JSON Lines** di Mentor)
  - [x] Prime statistiche: numero di tabelle, medie di righe/colonne/nulli
- **B**
  - [x] `indexer.py` collegato a `loader.py`: indice di `tables_10k.jsonl`, poi di `tables_100k.jsonl` _(rifatto col loader definitivo, PR #6)_
  - [x] Annotare tempi di indicizzazione e dimensione dell'indice per ogni dimensione (`results/index_metrics.csv`)
- **C**
  - [x] Tabelle in `data/test/tables_test.jsonl` (stesso formato di Mentor, una tabella per riga) + `expected.json` (top-k calcolate **a mano**)
  - [x] `bruteforce.py` + `test_correctness.py`: brute force == atteso

> Dipendenza: B e C hanno bisogno di `loader.py` entro **martedì a pranzo** (la riunione è slittata a lunedì). Nel frattempo B lavora su colonne di prova scritte in memoria (oggetti `Column`), che non dipendono dal formato del dataset.

## M2 – MergeList corretto · mer 9

**Fatto quando:** `python -m pytest` è tutto verde: MergeList == atteso == brute force.

- **B**
  - [x] `mergelist.py` (conteggio sugli id interni, campi memorizzati letti solo per i top-k) _(anticipato lun 7)_
  - [x] Esclusione della tabella query e ordinamento deterministico in caso di pareggi _(confrontato con `expected.json` di C: tutto verde)_
- **A**
  - [x] Notebook completo con tutte le statistiche della slide 4 (distribuzioni di righe, colonne, valori distinti, nulli)
  - [x] Statistica extra: distribuzione della lunghezza delle posting list (frequenza dei valori, scala logaritmica)
  - [x] Figure salvate in `results/figures/`
- **C**
  - [x] `experiments/`: campionamento delle query per fasce di |Q|, misura dei tempi, output CSV in `results/`
  - [x] Infrastruttura provata con `brute_force`, pronta ad accogliere MergeList

## M3 – Esperimenti · gio 10

**Fatto quando:** in `results/` ci sono i CSV e i grafici di tutti gli esperimenti.

- **C**
  - [x] Correttezza sul dataset reale: MergeList vs brute force su un campione di query (% di top-k identiche)
  - [x] Efficienza: tempo vs |Q|, tempo vs k, tempo vs lunghezza totale delle posting list lette; MergeList vs brute force
  - [x] **Scalabilità** (grafico per la relazione): tempo di MergeList a 10k, 100k e ~550k tabelle, con gli stessi tipi di query
  - [x] Per ogni esperimento: obiettivo, metrica, risultato in una riga (`experiments/motivazione_scelte_esperimenti.md`)
  - [x] Efficacia: giudizio a mano di 120 risultati di 25 query, accordo tra giudici e kappa (aggiunta rispetto al piano)
- **B**
  - [x] Metriche dell'indice (tempo, dimensione) sul dataset completo → con quelle di 10k e 100k formano il grafico di **scalabilità** dell'indicizzazione _(definitive con i doc values: 425 s e 291 MB sul completo; branch `b-metriche` ancora da unire)_
  - [x] Supporto a C sulle prestazioni: pareggi risolti con i doc values, −40% di tempo (PR #8)
  - [x] Elenco scritto delle sfide tecniche incontrate, con la soluzione adottata
- **A**
  - [x] Template comune delle slide (stile unico per tutti)
  - [x] Slide di introduzione + dataset

## M4 – Demo e slide v1 · ven 11

**Fatto quando:** c'è una bozza completa delle slide (tutte e tre le sezioni) e la demo gira sul portatile da cui si presenterà.

- **C**
  - [x] `demo/app.py` da terminale (`python -m demo.app`): query → top-k con overlap e tempo; titoli delle pagine con `demo/titoli.py`
  - [x] Slide di valutazione
  - [ ] Piano B per la demo: screenshot o breve video registrato (opzione `--registra` pronta)
- **B**
  - [ ] Slide su algoritmo, indice e sfide _(da confermare da Antonio)_
  - [ ] README "come eseguire" aggiornato (demo da terminale, `demo/titoli.py`), pulizia del codice
- **A**
  - [ ] Unire le tre sezioni nel deck, uniformare grafici e font
  - [ ] Controllare che ogni grafico abbia titolo, assi e unità

## M5 – Prova generale · sab 12

**Fatto quando:** è stata fatta una prova cronometrata ≤ 20 min, il codice è congelato e il deck è definitivo.

- **Tutti**
  - [ ] Prova completa in ordine A → B → C, ciascuno entro il proprio tempo
  - [ ] Correzioni emerse dalla prova
  - [ ] Congelare il codice: `git tag v1.0`
  - [ ] Demo provata sul portatile della presentazione, con l'indice già costruito

**Dom 13 – margine di sicurezza.** Consegna sul modulo entro le **18:00** (decidere chi consegna).

---

### Regola d'oro
Se qualcuno è bloccato per più di 2 ore, lo scrive nel gruppo. Il cammino critico è **loader (A) → indexer + MergeList (B) → esperimenti (C)**: un ritardo su A o B slitta tutto il resto.
