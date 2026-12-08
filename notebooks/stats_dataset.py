"""[Persona A] Statistiche sul dataset "tables" (slide 4 della consegna) in UNA passata in streaming.

Uso (nel container, dalla radice del repo):
    PYTHONPATH=. python notebooks/stats_dataset.py data/raw/tables_10k.jsonl          # prova (~5 s)
    PYTHONPATH=. python notebooks/stats_dataset.py data/raw/tables.tar.gz --out results  # dataset completo

Scrive in --out (default: results/stats_<nome file>/):
    summary.json                  numeri riassuntivi (medie, mediane, percentuali)
    dist_rows.csv                 n_righe        -> quante tabelle
    dist_cols.csv                 n_colonne      -> quante tabelle
    dist_null_cells.csv           celle nulle    -> quante tabelle
    dist_distinct.csv             valori distinti (nulli esclusi, numeri inclusi) -> quante colonne
    dist_distinct_indexed.csv     valori distinti indicizzati (come il loader: senza numeri) -> quante colonne

DEFINIZIONI (da riportare nelle slide)
    righe, colonne   da maxDimensions (indici da 0, quindi +1); se manca, dalle coordinate delle celle.
                     Le righe comprendono quelle di intestazione.
    cella dati       cella presente con isHeader=false.
    cella nulla      cella dati che normalize_value scarta come nulla: vuota, "—", "n/a", "unknown",
                     solo simboli... (NON i numeri, che sono contati a parte).
    cella numerica   cella dati non nulla che il loader scarta perché numero (DROP_NUMERIC).
    cella mancante   righe x colonne - celle presenti (celle unite o righe più corte).
    valori distinti  per colonna, dopo la normalizzazione del loader, nulli esclusi.
Le colonne sono costruite come in src/loader.py (raggruppando per Coordinates.column); il conteggio
"indicizzati" coincide con len(Column.values) di iter_columns (controllato da check_same_as_loader).
"""
import argparse
import csv
import json
import os
import time
from collections import Counter, defaultdict

import src.loader as L


def classify(raw):
    """('null', None) | ('num', valore) | ('text', valore), con le stesse regole del loader."""
    saved = L.DROP_NUMERIC
    L.DROP_NUMERIC = False          # normalizza senza scartare i numeri, poi li riconosce a parte
    try:
        v = L.normalize_value(raw)
    finally:
        L.DROP_NUMERIC = saved
    if v is None:
        return "null", None
    if L.is_numeric(v):
        return "num", v
    return "text", v


def table_dims(t):
    md = t.get("maxDimensions") or {}
    cells = t.get("cells") or []
    rows = md.get("row")
    cols = md.get("column")
    if rows is None:
        rows = max(((c.get("Coordinates") or {}).get("row", -1) for c in cells), default=-1)
    if cols is None:
        cols = max(((c.get("Coordinates") or {}).get("column", -1) for c in cells), default=-1)
    return int(rows) + 1, int(cols) + 1


def median_from_hist(hist):
    n = sum(hist.values())
    if n == 0:
        return None
    half, acc = (n - 1) / 2, 0
    for value in sorted(hist):
        acc += hist[value]
        if acc > half:
            return value


def mean_from_hist(hist):
    n = sum(hist.values())
    return sum(k * v for k, v in hist.items()) / n if n else None


def write_hist(path, hist, key_name, count_name):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([key_name, count_name])
        for k in sorted(hist):
            w.writerow([k, hist[k]])


def analyse(path, limit=None, progress_every=50_000):
    h_rows, h_cols, h_null, h_distinct, h_indexed = Counter(), Counter(), Counter(), Counter(), Counter()
    tot = Counter()  # contatori globali
    t0 = time.perf_counter()
    for i, t in enumerate(L.iter_tables(path, limit), start=1):
        n_rows, n_cols = table_dims(t)
        h_rows[n_rows] += 1
        h_cols[n_cols] += 1
        tot["tables"] += 1
        tot["has_keyColumn"] += t.get("keyColumn") is not None and t.get("keyColumn") != -1

        distinct = defaultdict(set)   # colonna -> valori non nulli (numeri inclusi)
        indexed = defaultdict(set)    # colonna -> valori indicizzati (senza numeri)
        has_header = set()
        cols_seen = set()
        n_present = n_null = 0
        for c in t.get("cells") or []:
            col = (c.get("Coordinates") or {}).get("column")
            if col is None:
                continue
            col = int(col)
            cols_seen.add(col)
            n_present += 1
            tot["cell_type_" + str(c.get("type"))] += 1
            if L._is_header(c):
                tot["header_cells"] += 1
                if (c.get("cleanedText") or "").strip():
                    has_header.add(col)
                continue
            tot["data_cells"] += 1
            kind, v = classify(c.get("cleanedText"))
            if kind == "null":
                n_null += 1
                continue
            distinct[col].add(v)
            if kind == "num":
                tot["numeric_cells"] += 1
            else:
                tot["text_cells"] += 1
                indexed[col].add(v)
        tot["null_cells"] += n_null
        tot["missing_cells"] += max(0, n_rows * n_cols - n_present)
        h_null[n_null] += 1

        # stesse colonne di table_to_columns: quelle viste + 0..maxDimensions.column se presente
        md_col = (t.get("maxDimensions") or {}).get("column")
        all_cols = cols_seen | (set(range(int(md_col) + 1)) if md_col is not None else set())
        for col in all_cols:
            tot["columns"] += 1
            tot["columns_with_header"] += col in has_header
            h_distinct[len(distinct.get(col, ()))] += 1
            n_idx = len(indexed.get(col, ()))
            h_indexed[n_idx] += 1
            tot["columns_empty_after_loader"] += n_idx == 0
            tot["indexed_values_total"] += n_idx

        if progress_every and i % progress_every == 0:
            print(f"  {i:,} tabelle, {time.perf_counter() - t0:.0f} s", flush=True)

    seconds = time.perf_counter() - t0
    data_cells = tot["data_cells"] or 1
    summary = {
        "file": path,
        "seconds": round(seconds, 1),
        "n_tables": tot["tables"],
        "n_columns": tot["columns"],
        "avg_rows_per_table": mean_from_hist(h_rows),
        "median_rows_per_table": median_from_hist(h_rows),
        "avg_cols_per_table": mean_from_hist(h_cols),
        "median_cols_per_table": median_from_hist(h_cols),
        "avg_null_cells_per_table": mean_from_hist(h_null),
        "median_null_cells_per_table": median_from_hist(h_null),
        "pct_tables_without_null_cells": h_null[0] / (tot["tables"] or 1),
        "data_cells": tot["data_cells"],
        "header_cells": tot["header_cells"],
        "pct_data_cells_null": tot["null_cells"] / data_cells,
        "pct_data_cells_numeric": tot["numeric_cells"] / data_cells,
        "pct_data_cells_text": tot["text_cells"] / data_cells,
        "missing_cells": tot["missing_cells"],
        "avg_distinct_values_per_column": mean_from_hist(h_distinct),
        "median_distinct_values_per_column": median_from_hist(h_distinct),
        "avg_indexed_values_per_column": mean_from_hist(h_indexed),
        "median_indexed_values_per_column": median_from_hist(h_indexed),
        "pct_columns_with_header": tot["columns_with_header"] / (tot["columns"] or 1),
        "pct_columns_empty_after_loader": tot["columns_empty_after_loader"] / (tot["columns"] or 1),
        "indexed_values_total": tot["indexed_values_total"],
        "pct_tables_with_keyColumn": tot["has_keyColumn"] / (tot["tables"] or 1),
        "cell_types": {k[len("cell_type_"):]: v for k, v in tot.items() if k.startswith("cell_type_")},
    }
    hists = {"rows": h_rows, "cols": h_cols, "null_cells": h_null,
             "distinct": h_distinct, "distinct_indexed": h_indexed}
    return summary, hists


def check_same_as_loader(path, limit=2000):
    """Controllo: i valori indicizzati per colonna coincidono con quelli di iter_columns."""
    ours = Counter()
    for t in L.iter_tables(path, limit):
        for col in L.table_to_columns(t):
            ours[len(col.values)] += 1
    _, hists = analyse(path, limit, progress_every=0)
    return ours == hists["distinct_indexed"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    name = os.path.basename(a.path).split(".")[0]
    out = a.out or os.path.join("results", f"stats_{name}")
    os.makedirs(out, exist_ok=True)

    print("controllo coerenza con il loader:", "OK" if check_same_as_loader(a.path) else "DIVERSO!")
    summary, hists = analyse(a.path, a.limit)
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    write_hist(os.path.join(out, "dist_rows.csv"), hists["rows"], "n_rows", "n_tables")
    write_hist(os.path.join(out, "dist_cols.csv"), hists["cols"], "n_cols", "n_tables")
    write_hist(os.path.join(out, "dist_null_cells.csv"), hists["null_cells"], "n_null_cells", "n_tables")
    write_hist(os.path.join(out, "dist_distinct.csv"), hists["distinct"], "n_distinct", "n_columns")
    write_hist(os.path.join(out, "dist_distinct_indexed.csv"), hists["distinct_indexed"],
               "n_distinct_indexed", "n_columns")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("file scritti in", out)


if __name__ == "__main__":
    main()
