"""Valori presenti nel maggior numero di colonne: serve a tarare NULL_VALUES del loader.
Uso (nel container): PYTHONPATH=. python notebooks/top_values.py data/raw/tables_10k.jsonl
"""
import sys
from collections import Counter
import src.loader as L

df = Counter()       # in quante colonne compare ogni valore normalizzato
dropped = Counter()  # valori scartati dal loader (nulli o numeri)
n_cols = 0
for t in L.iter_tables(sys.argv[1]):
    cols = {}
    for c in t.get("cells") or []:
        if L._is_header(c):
            continue
        col = (c.get("Coordinates") or {}).get("column")
        raw = c.get("cleanedText")
        v = L.normalize_value(raw)
        if v is None:
            if raw is not None:
                dropped[L._SPACES_RE.sub(" ", str(raw)).strip().lower()] += 1
            continue
        cols.setdefault(col, set()).add(v)
    n_cols += len(cols)
    for vals in cols.values():
        df.update(vals)

print(f"colonne con almeno un valore: {n_cols}")
print("\n== 60 valori presenti nel maggior numero di colonne ==")
for v, n in df.most_common(60):
    print(f"{n:7d}  {n/n_cols:6.2%}  {v!r}")
print("\n== 20 valori scartati più frequenti (nulli o numeri) ==")
for v, n in dropped.most_common(20):
    print(f"{n:7d}  {v!r}")