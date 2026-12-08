"""[Persona A] Grafici per la slide 4 (caratteristiche del dataset) dai CSV di stats_dataset.py.

Uso (nel container, dalla radice del repo):
    python notebooks/plots_dataset.py results/stats_tables          # dataset completo
    python notebooks/plots_dataset.py results/stats_tables_10k      # prova sul campione

Salva i PNG in results/figures/ (prefisso = nome della cartella delle statistiche).
Impostazione: titolo breve; numeri chiave (totale, mediana, media) in un riquadro dentro il
grafico; barra della classe che contiene la mediana in colore scuro; distribuzioni asimmetriche
in classi a potenze di 2 (1, 2, 3-4, 5-8, ...) con la coda rara riunita in un'ultima classe
"≥ N"; nota in basso con le definizioni.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import pandas as pd  # noqa: E402

BLUE = "#9dbbe0"        # barre normali
BLUE_DARK = "#2f6db5"   # classe della mediana
ORANGE = "#e08a2c"
ORANGE_LIGHT = "#f2c08f"
GREY = "#6b6b6b"
TAIL = 0.999            # le classi oltre il 99,9% cumulato finiscono nell'ultima classe "≥ N"

plt.rcParams.update({
    "figure.dpi": 150, "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 14, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "axes.axisbelow": True,
})


def fmt(n):
    """Intero con il punto delle migliaia: 550271 -> 550.271."""
    return f"{n:,.0f}".replace(",", ".")


def dec(x, nd=1):
    """Numero con la virgola decimale: 18.2 -> 18,2."""
    return f"{x:.{nd}f}".replace(".", ",")


THOUSANDS = mticker.FuncFormatter(lambda v, _: fmt(v))


def log_classes(df, key, count, start_zero=True):
    """Classi 0, 1, 2, 3-4, 5-8, 9-16, ... ; coda oltre il 99,9% riunita in "≥ N".

    Restituisce (etichette, valori, limiti) dove limiti[i] = (min, max) della classe.
    """
    s = df.set_index(key)[count]
    total = s.sum()
    maxv = int(s.index.max())
    bounds = [(0, 0)] if start_zero else []
    lo = 1
    while lo <= maxv:
        hi = lo if lo <= 2 else 2 * (lo - 1)
        bounds.append((lo, hi))
        lo = hi + 1
    labels, values, out_bounds, acc = [], [], [], 0
    for lo, hi in bounds:
        v = int(s[(s.index >= lo) & (s.index <= hi)].sum())
        if acc / total >= TAIL and lo > 0:      # coda: tutto il resto in un'unica classe
            v = int(s[s.index >= lo].sum())
            labels.append(f"≥ {lo}"); values.append(v); out_bounds.append((lo, maxv))
            break
        labels.append(str(lo) if lo == hi else f"{lo}-{hi}")
        values.append(v); out_bounds.append((lo, hi))
        acc += v
    return labels, values, out_bounds


def median_index(bounds, median):
    return next((i for i, (lo, hi) in enumerate(bounds) if lo <= median <= hi), None)


def stats_box(ax, lines, y=0.97):
    ax.text(0.98, y, "\n".join(lines), transform=ax.transAxes, ha="right", va="top",
            fontsize=10, linespacing=1.5, multialignment="left",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor="#cfcfcf"))


def bars(ax, labels, values, total, highlight=None):
    colors = [BLUE_DARK if i == highlight else BLUE for i in range(len(values))]
    ax.bar(range(len(values)), values, color=colors, width=0.8)
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    ax.yaxis.set_major_formatter(THOUSANDS)
    for i, v in enumerate(values):
        if v and v / total >= 0.01:
            ax.text(i, v, f"{100 * v / total:.0f}%", ha="center", va="bottom", fontsize=8,
                    color=GREY)


def footnote(fig, text):
    fig.text(0.01, 0.01, text, ha="left", va="bottom", fontsize=8, color=GREY)


def save(fig, out_dir, prefix, name):
    path = os.path.join(out_dir, f"{prefix}_{name}.png")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path)
    plt.close(fig)
    print("  ", path)


def main(stats_dir, out_dir="results/figures"):
    os.makedirs(out_dir, exist_ok=True)
    prefix = os.path.basename(os.path.normpath(stats_dir))
    S = json.load(open(os.path.join(stats_dir, "summary.json")))
    read = lambda n: pd.read_csv(os.path.join(stats_dir, n))  # noqa: E731
    nt, nc = S["n_tables"], S["n_columns"]
    source = "Dataset Mentor «tables»"

    # 1. Righe per tabella
    labels, values, b = log_classes(read("dist_rows.csv"), "n_rows", "n_tables", start_zero=False)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars(ax, labels, values, nt, median_index(b, S["median_rows_per_table"]))
    ax.set_title("Righe per tabella")
    ax.set(xlabel="numero di righe (classi)", ylabel="numero di tabelle")
    stats_box(ax, [f"Tabelle: {fmt(nt)}", f"Mediana: {S['median_rows_per_table']}",
                   f"Media: {dec(S['avg_rows_per_table'])}"])
    footnote(fig, f"{source}. Righe di intestazione incluse. Barra scura: classe che contiene la mediana.")
    save(fig, out_dir, prefix, "righe_per_tabella")

    # 2. Colonne per tabella (1..15, poi 16+)
    s = read("dist_cols.csv").set_index("n_cols")["n_tables"]
    cut = 15
    labels = [str(i) for i in range(1, cut + 1)] + [f"≥ {cut + 1}"]
    values = [int(s.get(i, 0)) for i in range(1, cut + 1)] + [int(s[s.index > cut].sum())]
    med = S["median_cols_per_table"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars(ax, labels, values, nt, med - 1 if med <= cut else cut)
    ax.set_title("Colonne per tabella")
    ax.set(xlabel="numero di colonne", ylabel="numero di tabelle")
    stats_box(ax, [f"Tabelle: {fmt(nt)}", f"Mediana: {med}",
                   f"Media: {dec(S['avg_cols_per_table'])}"])
    footnote(fig, f"{source}. Barra scura: mediana.")
    save(fig, out_dir, prefix, "colonne_per_tabella")

    # 3. Valori distinti per colonna: non nulli (numeri inclusi) vs indicizzati (numeri scartati)
    la, va, ba = log_classes(read("dist_distinct.csv"), "n_distinct", "n_columns")
    lb, vb, _ = log_classes(read("dist_distinct_indexed.csv"), "n_distinct_indexed", "n_columns")
    n = min(len(va), len(vb))   # stesse classi; la coda è già riunita in "≥ N"
    labels, va, vb = la[:n], va[:n], vb[:n]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = range(n)
    ax.bar([i - 0.2 for i in x], va, width=0.4, color=BLUE, label="valori non nulli (numeri inclusi)")
    ax.bar([i + 0.2 for i in x], vb, width=0.4, color=ORANGE, label="valori indicizzati (numeri scartati)")
    ax.set_xticks(list(x), labels, rotation=45, ha="right")
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.set_title("Valori distinti per colonna")
    ax.set(xlabel="valori distinti (classi)", ylabel="numero di colonne")
    ax.legend(frameon=False, loc="upper right")
    stats_box(ax, [f"Colonne: {fmt(nc)}",
                   f"Mediana: {S['median_distinct_values_per_column']} "
                   f"(indicizzati: {S['median_indexed_values_per_column']})",
                   f"Colonne vuote dopo la pulizia: {dec(100 * S['pct_columns_empty_after_loader'])}%"],
              y=0.78)
    footnote(fig, f"{source}. Valori dopo la normalizzazione del loader, nulli esclusi. "
                  "Classe 0 = colonna senza valori.")
    save(fig, out_dir, prefix, "valori_distinti_per_colonna")

    # 4. Celle nulle per tabella
    labels, values, b = log_classes(read("dist_null_cells.csv"), "n_null_cells", "n_tables")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars(ax, labels, values, nt, median_index(b, S["median_null_cells_per_table"]))
    ax.set_title("Celle nulle per tabella")
    ax.set(xlabel="celle nulle (classi)", ylabel="numero di tabelle")
    stats_box(ax, [f"Tabelle: {fmt(nt)}", f"Senza nulli: {100 * S['pct_tables_without_null_cells']:.0f}%",
                   f"Mediana: {S['median_null_cells_per_table']}",
                   f"Media: {dec(S['avg_null_cells_per_table'])}"])
    footnote(fig, f"{source}. Nulle: celle vuote, «—», «n/a», «unknown», solo simboli. "
                  "Barra scura: mediana.")
    save(fig, out_dir, prefix, "nulli_per_tabella")

    # 5. Composizione delle celle dati
    parts = [("testo (indicizzato)", S["pct_data_cells_text"], BLUE_DARK),
             ("numeri (scartati)", S["pct_data_cells_numeric"], ORANGE),
             ("nulli (scartati)", S["pct_data_cells_null"], "#b5b5b5")]
    fig, ax = plt.subplots(figsize=(9, 2.4))
    left = 0
    for name, p, c in parts:
        ax.barh(0, p, left=left, color=c, label=f"{name}: {dec(100 * p)}%")
        if p >= 0.15:
            ax.text(left + p / 2, 0, f"{dec(100 * p)}%", ha="center", va="center", color="white",
                    fontsize=12, fontweight="bold")
        left += p
    ax.set_xlim(0, 1)
    ax.set_yticks([])
    ax.grid(False)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.set_title("Celle dati: cosa entra nell'indice")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.3), ncol=3, frameon=False, fontsize=10)
    footnote(fig, f"{source}. {fmt(S['data_cells'])} celle dati (intestazioni escluse).")
    save(fig, out_dir, prefix, "composizione_celle")

    # 6. Tipo di cella dichiarato nel dataset
    ct = sorted(S["cell_types"].items(), key=lambda kv: -kv[1])
    tot = sum(v for _, v in ct)
    fig, ax = plt.subplots(figsize=(8, 4))
    bars(ax, [k for k, _ in ct], [v for _, v in ct], tot)
    ax.set_title("Tipo di cella dichiarato nel dataset")
    ax.set(ylabel="numero di celle")
    stats_box(ax, [f"Celle: {fmt(tot)}"])
    footnote(fig, f"{source}. Campo «type» di ogni cella.")
    save(fig, out_dir, prefix, "tipi_di_cella")


if __name__ == "__main__":
    main(sys.argv[1])
