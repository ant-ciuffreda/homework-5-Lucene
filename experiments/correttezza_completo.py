"""correttezza di MergeList sul dataset completo (esperimento 2 esteso).

Perché uno script a parte
-------------------------
Il brute force di src/bruteforce.py tiene in memoria tutte le colonne: sul dataset completo
(2,1 milioni di colonne) la memoria rischia di non bastare. Qui si fa lo stesso calcolo
LEGGENDO IL DATASET UNA VOLTA SOLA, colonna per colonna, senza tenerlo in memoria:
  - per ogni colonna si conta quanti valori ha in comune con ciascuna delle 150 query
    (l'overlap è già definitivo, perché la colonna è letta tutta intera);
  - per ogni query si tengono solo le 20 colonne migliori, ordinate come MergeList
    (overlap decrescente, a pari overlap col_id crescente confrontato come stringa);
  - la colonna della tabella della query è esclusa, le colonne con overlap 0 non contano.
Alla fine si confronta la top-k di MergeList con questa per k = 1, 5, 10, 20.
Misura solo la correttezza, non il tempo del brute force.

Le query sono quelle di results/query_esperimenti.json (le stesse di esperimenti.py).

Uso (dentro il container, dalla radice del repo):
    # prova veloce sul 10k: deve dare 600/600 come esperimenti.py
    python experiments/correttezza_completo.py --input data/raw/tables_10k.jsonl --index-dir indexes/tables_10k
    # dataset completo
    python experiments/correttezza_completo.py --input data/raw/tables.tar.gz --index-dir indexes/tables
"""
import argparse
import csv
import json
import os
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.loader import iter_columns     # noqa: E402

VALORI_K = [1, 5, 10, 20]
FILE_QUERY = "results/query_esperimenti.json"


def carica_query(percorso):
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)["query"]


def top_brute_force_in_streaming(percorso_input, query, k_max):
    """Una sola lettura del dataset: per ogni query le k_max colonne con overlap più alto."""
    # valore -> numeri delle query che lo contengono
    query_di_valore = defaultdict(list)
    for i, q in enumerate(query):
        for v in q["valori"]:
            query_di_valore[v].append(i)
    tabella_query = [q["table_id"] for q in query]
    migliori = [[] for _ in query]   # per query: lista di (-overlap, col_id)

    n_colonne = 0
    t0 = time.perf_counter()
    for col in iter_columns(percorso_input):
        if not col.values:
            continue
        n_colonne += 1
        overlap = defaultdict(int)
        for v in col.values:
            for i in query_di_valore.get(v, ()):
                overlap[i] += 1
        if overlap:
            col_id = col.col_id
            for i, ov in overlap.items():
                if col.table_id == tabella_query[i]:
                    continue                      # esclusione della tabella della query
                lista = migliori[i]
                lista.append((-ov, col_id))
                if len(lista) > 2000:             # ogni tanto si taglia: restano le migliori
                    lista.sort()
                    del lista[k_max:]
        if n_colonne % 200_000 == 0:
            print(f"  {n_colonne:>9} colonne lette ({time.perf_counter() - t0:.0f} s)")
    for lista in migliori:
        lista.sort()
        del lista[k_max:]
    print(f"  {n_colonne} colonne con valori lette in {time.perf_counter() - t0:.0f} s")
    return [[(col_id, -neg) for neg, col_id in lista] for lista in migliori]


def main():
    p = argparse.ArgumentParser(description="Correttezza di MergeList in streaming (ruolo C).")
    p.add_argument("--input", required=True, help="dataset: tables_10k.jsonl, tables_100k.jsonl o tables.tar.gz")
    p.add_argument("--index-dir", required=True, help="indice Lucene dello STESSO dataset")
    p.add_argument("--query-file", default=FILE_QUERY)
    p.add_argument("--out", default=None,
                   help="CSV di uscita (default: results/correttezza_<10k|100k|completo>.csv)")
    args = p.parse_args()

    dataset = os.path.basename(args.input).split(".")[0].replace("tables_", "")
    if dataset == "tables":
        dataset = "completo"
    out = args.out or f"results/correttezza_{dataset}.csv"

    query = carica_query(args.query_file)
    print(f"{len(query)} query da {args.query_file}")
    k_max = max(VALORI_K)

    print(f"Brute force in streaming su {args.input} ...")
    attese = top_brute_force_in_streaming(args.input, query, k_max)

    from src.mergelist import merge_list, open_index
    righe = []
    with open_index(args.index_dir) as reader:
        for q, attesa in zip(query, attese):
            valori = frozenset(q["valori"])
            for k in VALORI_K:
                trovata = [(r.col_id, r.overlap) for r in merge_list(reader, valori, k, q["table_id"])]
                identiche = trovata == attesa[:k]
                righe.append({"dataset": dataset, "query_id": q["query_id"], "query_col_id": q["col_id"],
                              "fascia": q["fascia"], "n_valori_query": len(valori), "k": k,
                              "n_risultati": len(trovata), "topk_identiche": identiche})
                if not identiche:
                    print(f"  DIVERSE: {q['query_id']} k={k}\n    MergeList:   {trovata}\n"
                          f"    brute force: {attesa[:k]}")

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(righe[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(righe)
    identiche = sum(r["topk_identiche"] for r in righe)
    print(f"\n{len(righe)} righe scritte in {out}")
    print(f"Classifiche identiche MergeList = brute force: {identiche}/{len(righe)}")


if __name__ == "__main__":
    main()