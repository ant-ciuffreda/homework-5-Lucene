"""[Persona B] Costo dei pareggi in MergeList: prima e dopo i doc values di col_id.

Problema (dagli esperimenti di C sul dataset completo): con query corte migliaia di colonne
hanno lo stesso overlap sul confine della top-k. Per ordinarle per col_id, MergeList leggeva i
campi memorizzati di ciascuna (~8 microsecondi l'una): sulla query q032 34.330 letture, 257 ms
su 338. Con il col_id anche come SortedDocValuesField basta l'ordinale (~1 microsecondo).

Lo script lancia le stesse 150 query di C (results/query_esperimenti.json) con k = 1, 5, 10, 20
sullo stesso indice e scrive results/pareggi_<etichetta>.csv. Misure come negli esperimenti di
C: query di riscaldamento, mediana di 3 ripetizioni, tabella della query esclusa.

Uso (nel container, dalla radice del repo):
    # PRIMA: indice costruito senza doc values (quello di oggi): merge_list torna al vecchio metodo
    python experiments/confronto_pareggi.py --index-dir indexes/tables --etichetta prima
    # DOPO: indice ricostruito con l'indexer nuovo
    python -m src.indexer --input data/raw/tables.tar.gz --index-dir indexes/tables_dv
    python experiments/confronto_pareggi.py --index-dir indexes/tables_dv --etichetta dopo
    # confronto (stesse top-k? quanto tempo risparmiato?)
    python experiments/confronto_pareggi.py --confronta
"""
import argparse
import csv
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.mergelist import merge_list_with_stats, open_index  # noqa: E402

QUERY_FILE = "results/query_esperimenti.json"
VALORI_K = [1, 5, 10, 20]
RIPETIZIONI = 3


def misura(index_dir: str, etichetta: str) -> str:
    queries = json.load(open(QUERY_FILE))["query"]
    out = f"results/pareggi_{etichetta}.csv"
    with open_index(index_dir) as reader, open(out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["query_id", "fascia", "k", "ms", "ms_liste", "n_postings_read",
                    "n_tie_candidates", "n_stored_read", "topk"])
        for q in queries[:10]:  # riscaldamento della JVM, non misurato
            merge_list_with_stats(reader, q["valori"], 20, q["table_id"])
        for q in queries:
            for k in VALORI_K:
                tempi, liste = [], []
                for _ in range(RIPETIZIONI):
                    res, st = merge_list_with_stats(reader, q["valori"], k, q["table_id"])
                    tempi.append(st["seconds_total"] * 1000)
                    liste.append(st["seconds_lists"] * 1000)
                topk = ";".join(f"{r.col_id}:{r.overlap}" for r in res)
                w.writerow([q["query_id"], q["fascia"], k, round(statistics.median(tempi), 4),
                            round(statistics.median(liste), 4), st["n_postings_read"],
                            st["n_tie_candidates"], st["n_stored_read"], topk])
    print(f"Scritto {out}")
    return out


def confronta():
    import pandas as pd
    a = pd.read_csv("results/pareggi_prima.csv", keep_default_na=False)
    b = pd.read_csv("results/pareggi_dopo.csv", keep_default_na=False)
    m = a.merge(b, on=["query_id", "fascia", "k"], suffixes=("_prima", "_dopo"))
    diverse = (m["topk_prima"] != m["topk_dopo"]).sum()
    print(f"Top-k diverse tra prima e dopo: {diverse} su {len(m)} (deve essere 0)")
    print(f"Tempo totale delle {len(m)} misure: prima {m.ms_prima.sum():.0f} ms, dopo {m.ms_dopo.sum():.0f} ms")
    print("\nMediane per k (ms):")
    print(m.groupby("k")[["ms_prima", "ms_dopo"]].median().round(3).to_string())
    print("\nLe 10 misure più lente prima:")
    cols = ["query_id", "fascia", "k", "n_tie_candidates_prima", "n_stored_read_prima",
            "n_stored_read_dopo", "ms_prima", "ms_dopo"]
    print(m.sort_values("ms_prima", ascending=False)[cols].head(10).round(2).to_string(index=False))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--index-dir")
    p.add_argument("--etichetta", choices=["prima", "dopo"])
    p.add_argument("--confronta", action="store_true")
    args = p.parse_args()
    if args.confronta:
        confronta()
    else:
        misura(args.index_dir, args.etichetta)


if __name__ == "__main__":
    main()
