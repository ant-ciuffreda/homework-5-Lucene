"""Distribuzione della lunghezza delle posting list dell'indice Lucene.

Per ogni valore indicizzato (termine del campo `val`) la lunghezza della posting list è il
numero di colonne che contengono quel valore (docFreq). È la statistica che spiega il costo di
MergeList: una query paga la somma delle lunghezze delle liste dei suoi valori (slide 24).

Uso (nel container, dalla radice del repo, dopo aver costruito l'indice):
    python -m notebooks.posting_lists indexes/tables_10k     # prova veloce
    python -m notebooks.posting_lists indexes/tables         # dataset completo

Scrive in results/posting_lists_<nome indice>/:
    summary.json            numero di valori distinti, posting totali, mediana/media, quote della coda
    dist_posting_length.csv lunghezza della lista -> quanti valori hanno quella lunghezza
    top_values.csv          i 100 valori con la posting list più lunga
e i grafici results/figures/posting_<nome indice>_*.png
"""
import csv
import heapq
import json
import os
import sys
import time
from collections import Counter

TOP_N = 100


def scan_terms(reader, field):
    """Una passata sul dizionario del campo: istogramma delle docFreq + i TOP_N valori più lunghi."""
    from org.apache.lucene.index import MultiTerms
    from org.apache.lucene.util import BytesRefIterator

    hist = Counter()
    top = []   # min-heap di (docFreq, valore)
    terms = MultiTerms.getTerms(reader, field)
    if terms is None:
        return hist, []
    it = terms.iterator()
    # In PyLucene il TermsEnum si scorre come iteratore Python dopo il cast a BytesRefIterator
    # (il metodo Java next() non è esposto con quel nome).
    for term in BytesRefIterator.cast_(it):
        df = it.docFreq()
        hist[df] += 1
        if len(top) < TOP_N:
            heapq.heappush(top, (df, term.utf8ToString()))
        elif df > top[0][0]:          # converto in stringa solo i candidati alla top
            heapq.heapreplace(top, (df, term.utf8ToString()))
    return hist, sorted(top, key=lambda x: (-x[0], x[1]))


def summarize(hist, n_docs):
    """Numeri chiave dall'istogramma {lunghezza: n_valori}."""
    n_terms = sum(hist.values())
    n_postings = sum(k * v for k, v in hist.items())
    lengths = sorted(hist)

    def quantile(q):
        target, acc = q * (n_terms - 1), 0
        for L in lengths:
            acc += hist[L]
            if acc > target:
                return L

    # quota delle posting che sta nell'1% / 0,1% dei valori con le liste più lunghe
    def share_of_top(fraction):
        k, acc_terms, acc_post = fraction * n_terms, 0, 0
        for L in reversed(lengths):
            take = min(hist[L], k - acc_terms)
            if take <= 0:
                break
            acc_terms += take
            acc_post += take * L
        return acc_post / n_postings if n_postings else 0

    return {
        "n_columns_indexed": n_docs,
        "n_distinct_values": n_terms,
        "n_postings": n_postings,
        "mean_posting_length": n_postings / n_terms if n_terms else 0,
        "median_posting_length": quantile(0.5),
        "p90_posting_length": quantile(0.9),
        "p99_posting_length": quantile(0.99),
        "max_posting_length": lengths[-1] if lengths else 0,
        "pct_values_in_one_column": hist[1] / n_terms if n_terms else 0,
        "share_postings_top1pct_values": share_of_top(0.01),
        "share_postings_top01pct_values": share_of_top(0.001),
    }


def plot(hist, top, S, out_dir, prefix):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from notebooks.plots_dataset import BLUE_DARK, ORANGE, GREY, dec, fmt, footnote, stats_box

    os.makedirs(out_dir, exist_ok=True)
    lengths = sorted(hist)

    # 1. Distribuzione: quanti valori hanno una posting list di lunghezza L (scala log-log)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(lengths, [hist[L] for L in lengths], s=6, color=BLUE_DARK)
    ax.set(xscale="log", yscale="log", xlabel="lunghezza della posting list (colonne che contengono il valore)",
           ylabel="numero di valori distinti")
    ax.set_title("Lunghezza delle posting list")
    stats_box(ax, [f"Valori distinti: {fmt(S['n_distinct_values'])}",
                   f"Mediana: {S['median_posting_length']} · media: {dec(S['mean_posting_length'])}",
                   f"In una sola colonna: {dec(100 * S['pct_values_in_one_column'])}%",
                   f"Massimo: {fmt(S['max_posting_length'])}"])
    footnote(fig, f"Indice Lucene «{S['index_dir']}», campo «val». Scala logaritmica su entrambi gli assi.")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(out_dir, f"{prefix}_distribuzione.png"))
    plt.close(fig)

    # 2. I 20 valori con le liste più lunghe
    top20 = top[:20][::-1]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh([v if len(v) <= 30 else v[:29] + "…" for _, v in top20], [df for df, _ in top20], color=ORANGE)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: fmt(x)))
    ax.grid(axis="x", color="#e6e6e6"); ax.grid(axis="y", visible=False)
    ax.set_title("Valori con le posting list più lunghe")
    ax.set(xlabel="colonne che contengono il valore")
    footnote(fig, f"Una query che contiene uno di questi valori legge tutta la sua lista. "
                  f"L'1% dei valori più frequenti copre il {dec(100 * S['share_postings_top1pct_values'])}% delle posting.")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(out_dir, f"{prefix}_valori_piu_frequenti.png"))
    plt.close(fig)


def main(index_dir):
    from src import lucene_env
    from src.indexer import FIELD_VAL
    from src.mergelist import open_index

    lucene_env.init()
    name = os.path.basename(os.path.normpath(index_dir))
    out = os.path.join("results", f"posting_lists_{name}")
    os.makedirs(out, exist_ok=True)

    t0 = time.perf_counter()
    with open_index(index_dir) as reader:
        hist, top = scan_terms(reader, FIELD_VAL)
        n_docs = reader.numDocs()
    S = summarize(hist, n_docs)
    S["index_dir"] = index_dir
    S["seconds"] = round(time.perf_counter() - t0, 1)

    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(S, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "dist_posting_length.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["posting_length", "n_values"])
        for L in sorted(hist):
            w.writerow([L, hist[L]])
    with open(os.path.join(out, "top_values.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["value", "posting_length"])
        for df, v in top:
            w.writerow([v, df])

    plot(hist, top, S, "results/figures", f"posting_{name}")
    print(json.dumps(S, indent=2, ensure_ascii=False))
    print("\nI 20 valori con le liste più lunghe:")
    for df, v in top[:20]:
        print(f"{df:9,d}  {v!r}")
    print("file scritti in", out, "e results/figures/")


if __name__ == "__main__":
    main(sys.argv[1])
