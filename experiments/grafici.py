"""Grafici degli esperimenti di MergeList (10k, 100k, dataset completo).

Legge i CSV scritti da experiments/esperimenti.py e salva i PNG in results/figures/ con il
prefisso "esperimenti_".

Grafici:
  1. tempo di MergeList per fascia di |Q| sui tre dataset
  2. MergeList contro brute force per fascia (scala logaritmica). Per il completo il tempo del
     brute force viene da results/bruteforce_completo.csv (scritto da bruteforce_completo.py);
  3. scalabilità: tempo mediano rispetto al numero di colonne del dataset
  4. tempo rispetto agli elementi letti dalle posting list (un punto per query)
  5. tempo rispetto a k
  6. prima e dopo la correzione dei pareggi
  7. quanta parte della query copre la prima colonna trovata (overlap / |Q|)

Tutti i tempi sono mediane delle 3 ripetizioni di ogni query (vedi esperimenti.py).
"""
import os
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import pandas as pd  # noqa: E402

# Colori e impostazioni come in notebooks/plots_dataset.py
BLUE = "#9dbbe0"
BLUE_DARK = "#2f6db5"
ORANGE = "#e08a2c"
ORANGE_LIGHT = "#f2c08f"
GREY = "#6b6b6b"
plt.rcParams.update({
    "figure.dpi": 150, "font.size": 11,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 14, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e6e6", "axes.axisbelow": True,
})

DATASET = ["10k", "100k", "completo"]
COLONNE = {"10k": 35_338, "100k": 377_772, "completo": 2_122_422}   # colonne indicizzate
COLORE = {"10k": BLUE, "100k": BLUE_DARK, "completo": ORANGE}
FASCE = ["3-5", "6-10", "11-25", "26-100", ">100"]
ETICHETTA_FASCIA = {"3-5": "3–5", "6-10": "6–10", "11-25": "11–25", "26-100": "26–100", ">100": "oltre 100"}
COLORE_FASCIA = ["#c9daf0", "#9dbbe0", "#6a98cf", "#2f6db5", "#1b4478"]   # da chiaro a scuro
K_GRAFICI = 10
FONTE = "150 query (30 per fascia di |Q|), stesse su tutti i dataset; mediana di 3 ripetizioni."


def fmt(n):
    return f"{n:,.0f}".replace(",", ".")


def dec(x, nd=2):
    return f"{x:.{nd}f}".replace(".", ",")


MS = mticker.FuncFormatter(lambda v, _: dec(v, 2) if v < 1 else (dec(v, 1) if v < 10 else fmt(v)))


def stats_box(ax, lines, x=0.98, y=0.97, ha="right"):
    ax.text(x, y, "\n".join(lines), transform=ax.transAxes, ha=ha, va="top", fontsize=10,
            linespacing=1.5, multialignment="left",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="white", edgecolor="#cfcfcf"))


def footnote(fig, text):
    larghezza = int(fig.get_figwidth() * 17)          # caratteri per riga, in base alla figura
    fig.text(0.01, 0.01, textwrap.fill(text, larghezza), ha="left", va="bottom", fontsize=8,
             color=GREY)


def save(fig, out_dir, name):
    path = os.path.join(out_dir, f"esperimenti_{name}.png")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(path)
    plt.close(fig)
    print("  ", path)


def carica(results_dir, sotto=""):
    dati = {}
    for d in DATASET:
        path = os.path.join(results_dir, sotto, f"esperimenti_{d}.csv")
        if os.path.exists(path):
            df = pd.read_csv(path)
            df["ml_ms"] = df["ml_secondi"] * 1000
            df["bf_ms"] = df["bf_secondi"] * 1000
            bf_path = os.path.join(results_dir, sotto, f"bruteforce_{d}.csv")
            if df["bf_ms"].isna().all() and os.path.exists(bf_path):
                # brute force misurato a parte (bruteforce_completo.py): non dipende da k,
                # quindi lo stesso tempo vale per tutte le righe della stessa query
                bf = pd.read_csv(bf_path).set_index("query_id")["bf_secondi"] * 1000
                df["bf_ms"] = df["query_id"].map(bf)
            dati[d] = df
    return dati


def mediane(df, col, k=K_GRAFICI):
    r = df[df["k"] == k]
    return [r.loc[r["fascia"] == f, col].median() for f in FASCE]


def barre_raggruppate(ax, gruppi, serie, colori, etichette, valori_testo=True, log=False):
    n = len(serie)
    w = 0.8 / n
    for j, (vals, c, lab) in enumerate(zip(serie, colori, etichette)):
        xs = [i + (j - (n - 1) / 2) * w for i in range(len(gruppi))]
        ax.bar(xs, vals, width=w, color=c, label=lab)
        if valori_testo:
            for x, v in zip(xs, vals):
                if pd.notna(v):
                    ax.text(x, v, dec(v, 2) if v < 10 else dec(v, 0), ha="center", va="bottom",
                            fontsize=7, color=GREY)
    ax.set_xticks(range(len(gruppi)), gruppi)
    if log:
        ax.set_yscale("log")


# ---------------------------------------------------------------------------------------------
def grafico_1(dati, out):
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ds = [d for d in DATASET if d in dati]
    barre_raggruppate(ax, [ETICHETTA_FASCIA[f] for f in FASCE], [mediane(dati[d], "ml_ms") for d in ds],
                      [COLORE[d] for d in ds], [f"{d} ({fmt(COLONNE[d])} colonne)" for d in ds])
    ax.set_title("MergeList: tempo per query, per fascia di |Q|")
    ax.set(xlabel="|Q| = valori distinti della query", ylabel=f"tempo mediano (ms), k = {K_GRAFICI}")
    ax.yaxis.set_major_formatter(MS)
    ax.legend(frameon=False, loc="upper left")
    footnote(fig, f"{FONTE} Ogni barra è la mediana delle 30 query della fascia.")
    save(fig, out, "1_mergelist_per_fascia")


def grafico_2(dati, out):
    ds = [d for d in DATASET if d in dati and dati[d]["bf_ms"].notna().any()]
    fig, axes = plt.subplots(1, len(ds), figsize=(4.6 * len(ds), 4.8), sharey=True)
    axes = [axes] if len(ds) == 1 else axes
    for ax, d in zip(axes, ds):
        ml, bf = mediane(dati[d], "ml_ms"), mediane(dati[d], "bf_ms")
        barre_raggruppate(ax, [ETICHETTA_FASCIA[f] for f in FASCE], [bf, ml], [ORANGE, BLUE_DARK],
                          ["brute force", "MergeList"], log=True)
        for i, (b, m) in enumerate(zip(bf, ml)):
            ax.text(i, b * 2.2, f"×{b / m:.0f}", ha="center", va="bottom", fontsize=9,
                    fontweight="bold", color=GREY)
        ax.set_title(f"{d} ({fmt(COLONNE[d])} colonne)", fontsize=12)
        ax.set_xlabel("|Q|")
        ax.tick_params(axis="x", labelsize=9)
    for ax in axes:
        ax.set_ylim(top=max(max(mediane(dati[d], "bf_ms")) for d in ds) * 8)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: dec(v, 2) if v < 1 else dec(v, 0)))
    axes[0].set_ylabel(f"tempo mediano (ms, scala log), k = {K_GRAFICI}")
    axes[0].legend(frameon=False, loc="upper left")
    fig.suptitle("MergeList contro brute force", x=0.01, ha="left", fontsize=14, fontweight="bold")
    footnote(fig, f"{FONTE} «×N»: quante volte MergeList è più veloce. Il brute force confronta la "
                  "query con tutte le colonne, già in memoria; sul completo è misurato con "
                  "experiments/bruteforce_completo.py (stesso codice e stesse query, senza Lucene).")
    save(fig, out, "2_mergelist_vs_bruteforce")


def grafico_3(dati, out):
    ds = [d for d in DATASET if d in dati]
    xs = [COLONNE[d] for d in ds]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    for f, c in zip(FASCE, COLORE_FASCIA):
        i = FASCE.index(f)
        ml = [mediane(dati[d], "ml_ms")[i] for d in ds]
        ax.plot(xs, ml, "-o", color=c, lw=2, label=f"MergeList, |Q| {ETICHETTA_FASCIA[f]}")
        bd = [d for d in ds if dati[d]["bf_ms"].notna().any()]
        bf = [mediane(dati[d], "bf_ms")[i] for d in bd]
        ax.plot([COLONNE[d] for d in bd], bf, "--s", color=c, lw=1.5, alpha=0.9)
    ax.plot([], [], "--s", color=GREY, label="brute force (stesse fasce)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(xs, [f"{d}\n{fmt(COLONNE[d])}" for d in ds])
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: dec(v, 2) if v < 1 else dec(v, 0)))
    ax.grid(True, axis="both", color="#e6e6e6")
    ax.set_title("Scalabilità: tempo per query al crescere del dataset")
    ax.set(xlabel="colonne indicizzate (scala log)", ylabel=f"tempo mediano (ms, scala log), k = {K_GRAFICI}")
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.0, 0.5))
    if "completo" in dati and dati["completo"]["bf_ms"].isna().all():
        stats_box(ax, ["Brute force sul completo:", "non misurato (memoria)"], x=0.98, y=0.6)
    footnote(fig, f"{FONTE} Linee piene: MergeList; tratteggiate: brute force.")
    save(fig, out, "3_scalabilita")


def grafico_4(dati, out):
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    for d in [d for d in DATASET if d in dati]:
        r = dati[d][dati[d]["k"] == K_GRAFICI]
        ax.scatter(r["n_postings_read"], r["ml_ms"], s=16, alpha=0.75, color=COLORE[d], label=d,
                   edgecolors="none")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.grid(True, axis="both", color="#e6e6e6")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: fmt(v)))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: dec(v, 2) if v < 1 else dec(v, 0)))
    ax.set_title("Il tempo dipende da quanti elementi si leggono")
    ax.set(xlabel="elementi letti dalle posting list (somma delle loro lunghezze, scala log)",
           ylabel=f"tempo (ms, scala log), k = {K_GRAFICI}")
    ax.legend(frameon=False, title="dataset", loc="upper left")
    footnote(fig, f"{FONTE} Un punto per query. Elementi letti = n_postings_read di MergeList.")
    save(fig, out, "4_tempo_vs_elementi_letti")


def grafico_5(dati, out):
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    ks = sorted(next(iter(dati.values()))["k"].unique())
    for d in [d for d in DATASET if d in dati]:
        med = [dati[d].loc[dati[d]["k"] == k, "ml_ms"].median() for k in ks]
        ax.plot(ks, med, "-o", color=COLORE[d], lw=2, label=d)
    ax.set_xticks(ks)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(MS)
    ax.set_title("MergeList: tempo al variare di k")
    ax.set(xlabel="k (risultati richiesti)", ylabel="tempo mediano (ms)")
    ax.legend(frameon=False, title="dataset", loc="upper left")
    footnote(fig, f"{FONTE} Mediana su tutte le 150 query: serve a vedere l'effetto di k, "
                  "non il tempo tipico di una query.")
    save(fig, out, "5_tempo_vs_k")


def grafico_6(dati, prima, out):
    ds = [d for d in DATASET if d in dati and d in prima]
    if not ds:
        print("   (grafico 6 saltato: manca results/prima_docvalues/)")
        return
    tot_prima = [prima[d]["ml_ms"].sum() for d in ds]
    tot_dopo = [dati[d]["ml_ms"].sum() for d in ds]
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    barre_raggruppate(ax, ds, [tot_prima, tot_dopo], [ORANGE_LIGHT, BLUE_DARK],
                      ["prima (campi memorizzati)", "dopo (doc values)"], valori_testo=False)
    for i, (p, q) in enumerate(zip(tot_prima, tot_dopo)):
        ax.text(i + 0.2, q, f"{fmt(q)} ms\n{100 * (q - p) / p:+.0f}%",
                ha="center", va="bottom", fontsize=9, fontweight="bold", color=BLUE_DARK)
        ax.text(i - 0.2, p, f"{fmt(p)} ms", ha="center", va="bottom", fontsize=8, color=GREY)
    ax.set_ylim(top=max(tot_prima) * 1.2)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: fmt(v)))
    ax.set_title("Correzione dei pareggi: tempo totale delle 600 misure")
    ax.set(xlabel="dataset", ylabel="somma dei tempi di MergeList (ms)")
    ax.legend(frameon=False, loc="upper left")
    footnote(fig, "150 query × k = 1, 5, 10, 20. Classifiche identiche prima e dopo (600/600). "
                  "Prima: 9/12; dopo: 10/12, stesso computer.")
    save(fig, out, "6_prima_dopo_pareggi")


def grafico_7(dati, out):
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ds = [d for d in DATASET if d in dati]
    serie = []
    for d in ds:
        r = dati[d][dati[d]["k"] == 1].copy()
        r["frazione"] = r["overlap_massimo"] / r["n_valori_query"]
        serie.append([r.loc[r["fascia"] == f, "frazione"].median() for f in FASCE])
    barre_raggruppate(ax, [ETICHETTA_FASCIA[f] for f in FASCE], serie, [COLORE[d] for d in ds], ds,
                      valori_testo=False)
    n = len(ds)
    for j, vals in enumerate(serie):
        for i, v in enumerate(vals):
            ax.text(i + (j - (n - 1) / 2) * 0.8 / n, v, f"{100 * v:.0f}%", ha="center", va="bottom",
                    fontsize=7, color=GREY)
    ax.set_ylim(0, 1.12)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.set_title("Quanta parte della query copre la prima colonna trovata")
    ax.set(xlabel="|Q| = valori distinti della query", ylabel="overlap della 1ª colonna / |Q| (mediana)")
    ax.legend(frameon=False, title="dataset", loc="upper right", ncol=3)
    senza = ", ".join(f"{d} {int((dati[d][dati[d]['k'] == 1]['n_risultati'] == 0).sum())}" for d in ds)
    footnote(fig, "150 query (30 per fascia di |Q|), stesse su tutti i dataset. Prima colonna = quella con "
                  "più valori in comune (colonne della tabella della query escluse); 100% = contiene tutti i "
                  f"valori della query. Query senza nessuna colonna in comune (contate come 0%): {senza}. "
                  "Con pochi valori la percentuale può assumere solo pochi valori (es. con 3 valori: 0, 33, "
                  "67 o 100%).")
    save(fig, out, "7_qualita_join_migliore")


def main(results_dir="results", out_dir="results/figures"):
    os.makedirs(out_dir, exist_ok=True)
    dati = carica(results_dir)
    if not dati:
        raise SystemExit(f"Nessun results/esperimenti_*.csv in {results_dir}")
    prima = carica(results_dir, "prima_docvalues")
    print("Grafici degli esperimenti:")
    grafico_1(dati, out_dir)
    grafico_2(dati, out_dir)
    grafico_3(dati, out_dir)
    grafico_4(dati, out_dir)
    grafico_5(dati, out_dir)
    grafico_6(dati, prima, out_dir)
    grafico_7(dati, out_dir)


if __name__ == "__main__":
    main()