"""[Persona B] Grafico di scalabilità dell'indicizzazione da results/index_metrics.csv.

Uso (nel container, dalla radice del repo):
    python experiments/plot_index_metrics.py

Per ogni dimensione del dataset (10k, 100k, completo) usa la MEDIANA delle ripetizioni presenti
nel CSV (barra) e l'intervallo min–max (segmento). Salva results/figures/index_scalabilita.png.
Stile allineato a notebooks/plots_dataset.py (A): stessi colori, titoli a sinistra, numeri
con il punto delle migliaia e la virgola decimale.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

CSV = "results/index_metrics.csv"
OUT = "results/figures/index_scalabilita.png"
# Numero di tabelle di ogni input (il dataset completo è stato contato: 550.271 righe non vuote)
N_TABLES = {"tables_10k": 10_000, "tables_100k": 100_000, "tables": 550_271}
LABELS = {"tables_10k": "10k", "tables_100k": "100k", "tables": "completo"}

BLUE = "#9dbbe0"
BLUE_DARK = "#2f6db5"
GREY = "#6b6b6b"
plt.rcParams.update({
    "figure.dpi": 150, "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 14, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "axes.axisbelow": True,
})


def fmt(n):
    return f"{n:,.0f}".replace(",", ".")


def dec(x, nd=1):
    return f"{x:.{nd}f}".replace(".", ",")


def summary(df: pd.DataFrame) -> pd.DataFrame:
    """Una riga per input: mediana, minimo e massimo del tempo, dimensione, conteggi."""
    df = df.copy()
    df["name"] = df["input"].map(lambda p: os.path.basename(p).split(".")[0])
    df = df[df["limit"].isna()]                       # solo i campioni interi, niente --limit
    g = df.groupby("name")
    out = pd.DataFrame({
        "runs": g.size(),
        "t_med": g["seconds_total"].median(),
        "t_min": g["seconds_total"].min(),
        "t_max": g["seconds_total"].max(),
        "mb": g["size_bytes"].median() / 1e6,
        "n_postings": g["n_postings"].first(),
        "n_docs": g["n_docs"].first(),
    })
    out = out.loc[[k for k in N_TABLES if k in out.index]]
    out["tables"] = [N_TABLES[k] for k in out.index]
    out["ms_per_table"] = out["t_med"] / out["tables"] * 1000
    out["bytes_per_value"] = out["mb"] * 1e6 / out["n_postings"]
    return out


def main():
    s = summary(pd.read_csv(CSV))
    labels = [f"{LABELS[k]}\n{fmt(t)} tabelle" for k, t in zip(s.index, s["tables"])]
    x = range(len(s))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6))

    # Tempo: mediana + intervallo min–max
    ax1.bar(x, s["t_med"], color=BLUE, width=0.6)
    ax1.errorbar(x, s["t_med"], yerr=[s["t_med"] - s["t_min"], s["t_max"] - s["t_med"]],
                 fmt="none", ecolor=BLUE_DARK, capsize=5, linewidth=1.5)
    for i, (t, ms, n) in enumerate(zip(s["t_med"], s["ms_per_table"], s["runs"])):
        ax1.text(i, s["t_max"].iloc[i] * 1.03, f"{dec(t)} s\n{dec(ms, 2)} ms/tabella\n({n} misure)",
                 ha="center", va="bottom", fontsize=9, color=GREY)
    ax1.set_title("Tempo di indicizzazione")
    ax1.set_ylabel("secondi (mediana)")
    ax1.set_ylim(0, s["t_max"].max() * 1.35)

    # Dimensione dell'indice
    ax2.bar(x, s["mb"], color=BLUE_DARK, width=0.6)
    for i, (mb, bpv, nv) in enumerate(zip(s["mb"], s["bytes_per_value"], s["n_postings"])):
        ax2.text(i, mb * 1.03, f"{dec(mb)} MB\n{dec(bpv)} byte/valore\n{fmt(nv)} valori",
                 ha="center", va="bottom", fontsize=9, color=GREY)
    ax2.set_title("Dimensione dell'indice")
    ax2.set_ylabel("MB su disco")
    ax2.set_ylim(0, s["mb"].max() * 1.35)

    for ax in (ax1, ax2):
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels)

    fig.text(0.01, 0.01,
             "Tempo totale di build_index (loader + Lucene + forceMerge). Barra = mediana, segmento = min–max "
             "delle ripetizioni, tutte nella stessa sessione.\nI tempi tra sessioni diverse possono variare "
             "fino a 2×: confrontare solo misure della stessa sessione.",
             fontsize=8, color=GREY)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fig.savefig(OUT)
    print(s[["runs", "t_med", "t_min", "t_max", "ms_per_table", "mb", "bytes_per_value"]].round(3).to_string())
    print(f"\nGrafico salvato in {OUT}")


if __name__ == "__main__":
    main()
