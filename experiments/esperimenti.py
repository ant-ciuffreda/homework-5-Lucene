"""esperimenti di correttezza ed efficienza di MergeList sul dataset vero.

A cosa serve
------------
Sceglie un campione di colonne del dataset da usare come query, divise in fasce per
numero di valori distinti |Q|, e per ogni query e ogni k:
  - lancia MergeList (merge_list_with_stats) e ne misura tempo e costi;
  - lancia il brute force e ne misura il tempo;
  - controlla che le due classifiche top-k siano identiche (correttezza sul dataset vero).
Scrive una riga per ogni (query, k) in un file CSV in results/: da cui si fanno i grafici.

Scelte (spiegate con le motivazioni in experiments/motivazione_scelte_esperimenti.md)
-----------------------------------------------------------------
  - Query = colonne vere del dataset, con esclusione della loro tabella.
  - Si scartano come query le colonne con meno di MIN_VALORI valori distinti.
  - FASCE di |Q|: 3-5, 6-10, 11-25, 26-100, oltre 100; QUERY_PER_FASCIA query per fascia,
    estratte a caso con un SEME fisso.
  - STESSE QUERY SU TUTTI I DATASET: le query si scelgono una volta sola dal campione 10k e
    si salvano in results/query_esperimenti.json; i lanci su 100k e sul dataset completo
    riusano quel file. I campioni sono le prime N tabelle, quindi ogni colonna del 10k esiste
    anche negli indici più grandi: nel confronto di scalabilità cambia solo la dimensione.
  - k = 1, 5, 10, 20.
  - Ogni misura è ripetuta RIPETIZIONI volte e si tiene la MEDIANA (una misura singola può
    essere falsata dal computer). Prima delle misure si effettua qualche query di "riscaldamento" non
    misurata, perché la prima chiamata a Java è sempre più lenta.
  - Il brute force non dipende da k: si misura una volta per query con il k più grande, e la
    classifica per i k più piccoli è l'inizio della stessa lista (stesso ordinamento sort_key).

Memoria: il brute force tiene in memoria tutte le colonne del file. Va bene per tables_10k e
tables_100k; sul dataset completo non basta: lì si lancia con --senza-bruteforce (solo MergeList).

Uso (dentro il container, dalla radice del repo; gli indici vanno costruiti prima con src.indexer):
    # 1. 10k: sceglie le query, le salva in results/query_esperimenti.json, misura tutto
    python experiments/esperimenti.py --input data/raw/tables_10k.jsonl --index-dir indexes/tables_10k
    # 2. 100k: riusa le stesse query
    python experiments/esperimenti.py --input data/raw/tables_100k.jsonl --index-dir indexes/tables_100k
    # 3. completo: stesse query, solo MergeList
    python experiments/esperimenti.py --input data/raw/tables.tar.gz --index-dir indexes/tables --senza-bruteforce
Per riscegliere le query da capo: cancellare results/query_esperimenti.json.
"""
import argparse
import csv
import json
import os
import random
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.bruteforce import brute_force          # noqa: E402
from src.loader import Column, iter_columns     # noqa: E402

MIN_VALORI = 3
FASCE = [("3-5", 3, 5), ("6-10", 6, 10), ("11-25", 11, 25), ("26-100", 26, 100), (">100", 101, None)]
VALORI_K = [1, 5, 10, 20]
QUERY_PER_FASCIA = 30
RIPETIZIONI = 3
SEME = 42
N_RISCALDAMENTO = 5
FILE_QUERY = "results/query_esperimenti.json"

COLONNE_CSV = [
    "dataset", "query_id", "query_col_id", "fascia", "n_valori_query", "k",
    # MergeList: tempi (mediana delle ripetizioni) e costi (uguali a ogni ripetizione)
    "ml_secondi", "ml_secondi_liste", "n_lists_read", "n_missing", "n_postings_read",
    "n_candidates", "n_excluded", "n_stored_read", "n_tie_candidates",
    # brute force
    "bf_secondi", "n_colonne_confrontate",
    # risultato
    "n_risultati", "overlap_massimo", "topk_identiche",
]


def fascia_di(n):
    """Nome della fascia di |Q| a cui appartiene una query con n valori (None se nessuna)."""
    for nome, minimo, massimo in FASCE:
        if n >= minimo and (massimo is None or n <= massimo):
            return nome
    return None


def scegli_query(colonne, per_fascia, seme):
    """Per ogni fascia estrae a caso `per_fascia` colonne (o tutte, se sono meno)."""
    per_fasce = {nome: [] for nome, _, _ in FASCE}
    for col in colonne:
        if len(col.values) >= MIN_VALORI:
            per_fasce[fascia_di(len(col.values))].append(col)
    rng = random.Random(seme)
    scelte = []
    for nome, _, _ in FASCE:
        candidate = sorted(per_fasce[nome], key=lambda c: c.col_id)   # ordine fisso prima del sorteggio
        n = min(per_fascia, len(candidate))
        print(f"  fascia {nome:>7}: {len(candidate):>7} colonne candidate, ne prendo {n}")
        scelte += [(nome, c) for c in rng.sample(candidate, n)]
    return scelte


def salva_query(query, percorso, origine, seme):
    dati = {"origine": origine, "seme": seme, "min_valori": MIN_VALORI,
            "query": [{"query_id": f"q{i:03d}", "fascia": f, "col_id": c.col_id,
                       "table_id": c.table_id, "col_name": c.col_name, "valori": sorted(c.values)}
                      for i, (f, c) in enumerate(query, start=1)]}
    os.makedirs(os.path.dirname(percorso) or ".", exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)


def carica_query(percorso):
    with open(percorso, encoding="utf-8") as f:
        dati = json.load(f)
    query = []
    for q in dati["query"]:
        col_idx = int(q["col_id"].rsplit("#", 1)[1])
        query.append((q["fascia"], Column(table_id=q["table_id"], col_idx=col_idx,
                                          col_name=q["col_name"], values=frozenset(q["valori"]))))
    return query, dati["origine"]


def classifica(risultati):
    return [(r.col_id, r.overlap) for r in risultati]


def misura_mergelist(reader, valori, k, escludi, ripetizioni):
    """Esegue MergeList `ripetizioni` volte: restituisce risultati, costi, mediane dei tempi."""
    from src.mergelist import merge_list_with_stats
    tempi, tempi_liste = [], []
    for _ in range(ripetizioni):
        risultati, stats = merge_list_with_stats(reader, valori, k, escludi)
        tempi.append(stats["seconds_total"])
        tempi_liste.append(stats["seconds_lists"])
    return risultati, stats, statistics.median(tempi), statistics.median(tempi_liste)


def misura_bruteforce(colonne, valori, k, escludi, ripetizioni):
    tempi = []
    for _ in range(ripetizioni):
        t0 = time.perf_counter()
        risultati = brute_force(colonne, valori, k, escludi)
        tempi.append(time.perf_counter() - t0)
    return risultati, statistics.median(tempi)


def main():
    p = argparse.ArgumentParser(description="Esperimenti MergeList vs brute force (ruolo C).")
    p.add_argument("--input", required=True, help="dataset: tables_10k.jsonl, tables_100k.jsonl o tables.tar.gz")
    p.add_argument("--index-dir", required=True, help="indice Lucene dello STESSO campione")
    p.add_argument("--out", default=None, help="CSV di uscita (default: results/esperimenti_<10k|100k|completo>.csv)")
    p.add_argument("--per-fascia", type=int, default=QUERY_PER_FASCIA)
    p.add_argument("--ripetizioni", type=int, default=RIPETIZIONI)
    p.add_argument("--seme", type=int, default=SEME)
    p.add_argument("--query-file", default=FILE_QUERY,
                   help="file delle query: se esiste si riusa, altrimenti si crea da --input")
    p.add_argument("--senza-bruteforce", action="store_true",
                   help="misura solo MergeList (per il dataset completo, che non sta in memoria)")
    args = p.parse_args()

    from src.mergelist import open_index

    # Nome del dataset nel CSV e nel file di uscita: tables_10k -> 10k, tables_100k -> 100k,
    # tables (dataset completo, tables.tar.gz) -> completo.
    dataset = os.path.basename(args.input).split(".")[0].replace("tables_", "")
    if dataset == "tables":
        dataset = "completo"
    out = args.out or f"results/esperimenti_{dataset}.csv"

    colonne = []
    if not args.senza_bruteforce or not os.path.exists(args.query_file):
        print(f"Leggo le colonne di {args.input} ...")
        t0 = time.perf_counter()
        colonne = [c for c in iter_columns(args.input) if c.values]   # le colonne vuote non contano
        print(f"  {len(colonne)} colonne con valori, in {time.perf_counter() - t0:.1f} s")

    if os.path.exists(args.query_file):
        query, origine = carica_query(args.query_file)
        print(f"Riuso le {len(query)} query di {args.query_file} (scelte da {origine})")
    else:
        print(f"Scelgo le query da {args.input}:")
        query = scegli_query(colonne, args.per_fascia, args.seme)
        salva_query(query, args.query_file, os.path.basename(args.input), args.seme)
        print(f"  {len(query)} query salvate in {args.query_file}")
    k_max = max(VALORI_K)

    righe = []
    with open_index(args.index_dir) as reader:
        # Riscaldamento: le prime chiamate a Java sono più lente, non vengono misurate.
        for _, col in query[:N_RISCALDAMENTO]:
            misura_mergelist(reader, col.values, 10, col.table_id, 1)

        for i, (nome_fascia, col) in enumerate(query, start=1):
            escludi = col.table_id
            if args.senza_bruteforce:
                bf_risultati, bf_secondi = None, None
            else:
                bf_risultati, bf_secondi = misura_bruteforce(colonne, col.values, k_max, escludi,
                                                             args.ripetizioni)
            for k in VALORI_K:
                ml_risultati, stats, ml_secondi, ml_liste = misura_mergelist(
                    reader, col.values, k, escludi, args.ripetizioni)
                righe.append({
                    "dataset": dataset,
                    "query_id": f"q{i:03d}",
                    "query_col_id": col.col_id,
                    "fascia": nome_fascia,
                    "n_valori_query": len(col.values),
                    "k": k,
                    "ml_secondi": f"{ml_secondi:.6f}",
                    "ml_secondi_liste": f"{ml_liste:.6f}",
                    "n_lists_read": stats["n_lists_read"],
                    "n_missing": stats["n_missing"],
                    "n_postings_read": stats["n_postings_read"],
                    "n_candidates": stats["n_candidates"],
                    "n_excluded": stats["n_excluded"],
                    "n_stored_read": stats["n_stored_read"],
                    "n_tie_candidates": stats["n_tie_candidates"],
                    "bf_secondi": "" if bf_secondi is None else f"{bf_secondi:.6f}",
                    "n_colonne_confrontate": len(colonne) if colonne else "",
                    "n_risultati": len(ml_risultati),
                    "overlap_massimo": ml_risultati[0].overlap if ml_risultati else 0,
                    "topk_identiche": ("" if bf_risultati is None
                                       else classifica(ml_risultati) == classifica(bf_risultati[:k])),
                })
            bf_testo = "" if bf_secondi is None else f"   brute force {bf_secondi * 1000:9.2f} ms"
            print(f"  {i:>3}/{len(query)}  {nome_fascia:>7}  |Q|={len(col.values):<5} "
                  f"MergeList {ml_secondi * 1000:8.2f} ms{bf_testo}")

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNE_CSV, lineterminator="\n")
        w.writeheader()
        w.writerows(righe)

    print(f"\n{len(righe)} righe scritte in {out}")
    if not args.senza_bruteforce:
        identiche = sum(r["topk_identiche"] is True for r in righe)
        print(f"Classifiche identiche MergeList = brute force: {identiche}/{len(righe)}")


if __name__ == "__main__":
    main()