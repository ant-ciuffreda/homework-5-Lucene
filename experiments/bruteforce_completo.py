"""Tempo del brute force sul dataset completo, query per query (completa l'esperimento 2/3).

In esperimenti.py il brute force sul completo non si misura perché, nello stesso programma,
ci sarebbero insieme le 2,1 milioni di colonne in memoria e Java (Lucene). Qui si misura SOLO il
brute force, senza avviare Java, con lo stesso src/bruteforce.py e lo stesso protocollo:
  - le stesse 150 query di results/query_esperimenti.json, esclusa la tabella della query;
  - k = 20 (il brute force non dipende da k: le top-k più piccole sono l'inizio della lista);
  - 3 ripetizioni per query, si tiene la mediana.

Memoria: sul 100k le colonne occupano circa 0,65 GB, quindi sul completo circa 3,5 GB. Per
risparmiare, ogni valore uguale è tenuto in memoria una volta sola (sys.intern: stesse
stringhe, stesso risultato). Durante il caricamento si controlla la memoria ancora libera: se
scende sotto --min-libera-mb lo script si ferma con un messaggio, prima che il sistema lo
interrompa a metà.
"""
import argparse
import csv
import json
import os
import resource
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.bruteforce import brute_force          # noqa: E402
from src.loader import Column, iter_columns     # noqa: E402

K = 20


def memoria_libera_mb():
    """MemAvailable da /proc/meminfo (Linux), in MB; None se non disponibile."""
    try:
        with open("/proc/meminfo") as f:
            for riga in f:
                if riga.startswith("MemAvailable:"):
                    return int(riga.split()[1]) / 1024
    except OSError:
        return None
    return None


def memoria_usata_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 ** 2


def carica_colonne(percorso, min_libera_mb):
    colonne = []
    t0 = time.perf_counter()
    for col in iter_columns(percorso):
        if not col.values:
            continue
        colonne.append(Column(table_id=sys.intern(col.table_id), col_idx=col.col_idx,
                              col_name=col.col_name,
                              values=frozenset(sys.intern(v) for v in col.values)))
        if len(colonne) % 100_000 == 0:
            libera = memoria_libera_mb()
            print(f"  {len(colonne):>9} colonne, {memoria_usata_gb():.2f} GB usati, "
                  f"{'?' if libera is None else f'{libera / 1024:.2f}'} GB ancora liberi "
                  f"({time.perf_counter() - t0:.0f} s)")
            if libera is not None and libera < min_libera_mb:
                sys.exit(f"\nFERMATO: restano solo {libera:.0f} MB liberi. Il brute force sul "
                         f"completo non sta in memoria su questo computer "
                         f"({len(colonne)} colonne caricate, {memoria_usata_gb():.2f} GB usati).")
    print(f"  {len(colonne)} colonne con valori, {memoria_usata_gb():.2f} GB usati, "
          f"in {time.perf_counter() - t0:.0f} s")
    return colonne


def main():
    p = argparse.ArgumentParser(description="Tempo del brute force sul dataset completo (ruolo C).")
    p.add_argument("--input", default="data/raw/tables.tar.gz")
    p.add_argument("--query-file", default="results/query_esperimenti.json")
    p.add_argument("--out", default="results/bruteforce_completo.csv")
    p.add_argument("--ripetizioni", type=int, default=3)
    p.add_argument("--min-libera-mb", type=int, default=400)
    args = p.parse_args()

    with open(args.query_file, encoding="utf-8") as f:
        query = json.load(f)["query"]
    print(f"{len(query)} query da {args.query_file}")

    print(f"Carico le colonne di {args.input} ...")
    colonne = carica_colonne(args.input, args.min_libera_mb)

    # una query a vuoto, come il riscaldamento di esperimenti.py
    brute_force(colonne, frozenset(query[0]["valori"]), K, query[0]["table_id"])

    righe = []
    t0 = time.perf_counter()
    for i, q in enumerate(query, start=1):
        valori = frozenset(q["valori"])
        tempi = []
        for _ in range(args.ripetizioni):
            t = time.perf_counter()
            brute_force(colonne, valori, K, q["table_id"])
            tempi.append(time.perf_counter() - t)
        mediana = statistics.median(tempi)
        righe.append({"dataset": "completo", "query_id": q["query_id"], "query_col_id": q["col_id"],
                      "fascia": q["fascia"], "n_valori_query": len(valori), "k": K,
                      "bf_secondi": f"{mediana:.6f}", "n_colonne_confrontate": len(colonne)})
        print(f"  {i:>3}/{len(query)}  {q['fascia']:>7}  |Q|={len(valori):<5} "
              f"brute force {mediana * 1000:9.1f} ms   ({time.perf_counter() - t0:.0f} s)")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(righe[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(righe)
    print(f"\n{len(righe)} righe scritte in {args.out}")
    for fascia in ["3-5", "6-10", "11-25", "26-100", ">100"]:
        t = [float(r["bf_secondi"]) * 1000 for r in righe if r["fascia"] == fascia]
        if t:
            print(f"  fascia {fascia:>7}: mediana {statistics.median(t):8.1f} ms")


if __name__ == "__main__":
    main()