"""Demo di MergeList da terminale: scrivi dei valori, vedi le colonne joinabili.

Che cosa fa
    1. apre l'indice Lucene UNA volta sola (aprirlo costa qualche secondo, le query no);
    2. chiede una query: valori separati da virgole, per esempio  rome, milan, turin
    3. normalizza i valori con le stesse regole del loader (normalize_value), così la query
       è scritta nello stesso modo dei valori indicizzati;
    4. lancia merge_list_with_stats e stampa le prime k colonne: posizione, overlap,
       quanta parte della query copre la colonna, pagina Wikipedia, nome della colonna
       (il titolo della pagina compare se esiste demo/titoli.tsv, creato da demo/titoli.py;
       altrimenti si vede l'identificativo della tabella);
    5. sotto, il costo della query: tempo in ms, posting list lette, elementi letti
       (è il costo della slide 24: somma delle lunghezze delle posting list).

Comandi dentro la demo
    rome, milan, turin     una query (valori separati da virgole)
    :k 5                   cambia il numero di risultati (k)
    :esempi                elenca le query di esempio
    :1  :2  :3 ...         lancia la query di esempio con quel numero
    :esci                  chiude (anche Ctrl+D)

Uso (nel terminale del container, dalla radice del repo):
    python -m demo.app                                    # indice completo, k = 10
    python -m demo.app --index-dir indexes/tables_10k     # indice piccolo, si apre subito
    python -m demo.app --registra demo/sessione.txt       # salva anche tutto l'output (piano B)

Piano B: con --registra ogni query e i suoi risultati finiscono anche nel file indicato;
se all'esame la demo non parte, si mostra quel file (o gli screenshot fatti prima).
"""
import argparse
import sys

from src.loader import normalize_value
from src.mergelist import merge_list_with_stats, open_index

# Query di esempio per la presentazione. DA PROVARE prima dell'esame sull'indice che si usa
# e tenere solo quelle con risultati belli da mostrare.
ESEMPI = [
    "rome, milan, turin, naples, florence",
    "italy, france, germany, spain, portugal, greece",
    "nintendo, sega, capcom, konami, namco, square enix",
]


def numero(n):
    """2122422 -> '2.122.422' (separatore delle migliaia all'italiana)."""
    return f"{n:,}".replace(",", ".")


def carica_titoli(path="demo/titoli.tsv"):
    """identificativo della tabella -> titolo della pagina (file creato da demo/titoli.py).

    Se il file non c'è, la demo funziona lo stesso e mostra l'identificativo."""
    titoli = {}
    try:
        with open(path, encoding="utf-8") as f:
            for riga in f:
                tid, _, titolo = riga.rstrip("\n").partition("\t")
                if titolo:
                    titoli[tid] = titolo
    except FileNotFoundError:
        pass
    return titoli


TITOLI = {}  # riempito in main()


def nome_tabella(table_id, larghezza=34):
    """Titolo della pagina se lo conosciamo, altrimenti l'identificativo; tagliato se lungo."""
    t = TITOLI.get(table_id, table_id)
    return t if len(t) <= larghezza else t[:larghezza - 1] + "…"


class Uscita:
    """Scrive sullo schermo e, se richiesto, anche in un file (per il piano B)."""

    def __init__(self, path=None):
        self.file = open(path, "a", encoding="utf-8") if path else None

    def __call__(self, testo=""):
        print(testo)
        if self.file:
            self.file.write(testo + "\n")
            self.file.flush()  # scrive subito: se il programma si chiude, il file è già completo

    def chiudi(self):
        if self.file:
            self.file.close()


def prepara_query(testo):
    """Da 'Rome,  MILAN , rome' a ({'rome', 'milan'}, scartati).

    Ogni pezzo tra virgole passa da normalize_value (minuscole, spazi, ecc.): i valori che il
    loader scarterebbe (vuoti, solo simboli, numeri, valori nulli) vengono scartati anche qui,
    perché nell'indice non ci sono e non potrebbero mai trovare nulla.
    """
    valori, scartati = [], []
    for pezzo in testo.split(","):
        pezzo = pezzo.strip()
        if not pezzo:
            continue
        v = normalize_value(pezzo)
        if v is None:
            scartati.append(pezzo)
        elif v not in valori:  # la query è un insieme: niente doppioni
            valori.append(v)
    return valori, scartati


def esegui(reader, testo, k, out):
    valori, scartati = prepara_query(testo)
    out()
    out(f"Query ({len(valori)} valori): {', '.join(valori)}")
    if scartati:
        out(f"  scartati dalla normalizzazione: {', '.join(scartati)}")
    if not valori:
        out("  nessun valore valido: scrivi parole separate da virgole")
        return

    risultati, stats = merge_list_with_stats(reader, valori, k)

    if not risultati:
        out("  nessuna colonna ha valori in comune con la query")
    else:
        out(f"  {'pos':>3}  {'overlap':>7}  {'copertura':>9}  {'pagina':<34}  colonna")
        for pos, r in enumerate(risultati, start=1):
            copertura = f"{100 * r.overlap / len(valori):.0f}%"  # overlap / |Q|
            out(f"  {pos:>3}  {r.overlap:>7}  {copertura:>9}  {nome_tabella(r.table_id):<34}  "
                f"{r.col_name or '(senza nome)'}")

    # il costo della query (slide 24): tempo e lunghezza delle posting list lette
    ms = f"{1000 * stats['seconds_total']:.2f}".replace(".", ",")
    out(f"  tempo {ms} ms  |  posting list lette "
        f"{stats['n_lists_read']} (valori assenti dall'indice {stats['n_missing']})  |  "
        f"elementi letti {numero(stats['n_postings_read'])}  |  colonne candidate "
        f"{numero(stats['n_candidates'])}")


def main():
    parser = argparse.ArgumentParser(description="Demo di MergeList da terminale.")
    parser.add_argument("--index-dir", default="indexes/tables",
                        help="cartella dell'indice (default: dataset completo)")
    parser.add_argument("--k", type=int, default=10, help="numero di risultati (default 10)")
    parser.add_argument("--registra", default=None,
                        help="file in cui salvare anche l'output (piano B)")
    args = parser.parse_args()

    out = Uscita(args.registra)
    TITOLI.update(carica_titoli())
    if TITOLI:
        print(f"Titoli delle pagine caricati: {numero(len(TITOLI))}")
    else:
        print("demo/titoli.tsv non trovato: mostro l'identificativo delle tabelle "
              "(per i titoli: python -m demo.titoli)")
    k = args.k
    print(f"Apro l'indice {args.index_dir} ...")
    try:
        with open_index(args.index_dir) as reader:
            out(f"Indice {args.index_dir}: {numero(reader.numDocs())} colonne indicizzate. "
                f"k = {k}. Scrivi valori separati da virgole (:esempi, :k N, :esci).")
            while True:
                try:
                    testo = input("\nquery> ").strip()
                except (EOFError, KeyboardInterrupt):  # Ctrl+D o Ctrl+C
                    print()
                    break
                if not testo:
                    continue
                if testo in (":esci", ":q", "esci"):
                    break
                if testo == ":esempi":
                    for i, e in enumerate(ESEMPI, start=1):
                        print(f"  :{i}  {e}")
                    continue
                if testo.startswith(":k"):
                    try:
                        k = max(1, int(testo[2:]))
                        print(f"  k = {k}")
                    except ValueError:
                        print("  scrivi per esempio  :k 5")
                    continue
                if testo[0] == ":" and testo[1:].isdigit():
                    n = int(testo[1:])
                    if 1 <= n <= len(ESEMPI):
                        testo = ESEMPI[n - 1]
                    else:
                        print(f"  esempi disponibili: da :1 a :{len(ESEMPI)}")
                        continue
                esegui(reader, testo, k, out)
    except Exception as e:  # di solito: indice non trovato o Lucene non disponibile
        sys.exit(f"Errore: {e}\nControlla che l'indice esista ({args.index_dir}) e di essere "
                 f"nel terminale del container, dalla radice del repo.")
    finally:
        out.chiudi()


if __name__ == "__main__":
    main()
