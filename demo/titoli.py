"""Crea demo/titoli.tsv: per ogni tabella, il titolo della pagina Wikipedia da cui viene.

Perché serve
    L'indice Lucene salva per ogni colonna solo l'identificativo della tabella (tipo
    5a708c79c868a712fd72c41e), non il titolo della pagina. Nella demo l'identificativo non dice
    niente a chi guarda; il titolo sì ("List of Nintendo DS games"). Questo script legge il
    dataset UNA volta sola e scrive un file con due colonne separate da tabulazione:
        identificativo<TAB>titolo della pagina
    demo/app.py, se trova il file, mostra il titolo al posto dell'identificativo.

Il titolo è il campo referenceContext della tabella (lo stesso usato per i link nell'efficacia).

Uso (nel terminale del container, dalla radice del repo; sul completo ci vogliono alcuni minuti):
    python -m demo.titoli                                    # dataset completo
    python -m demo.titoli --input data/raw/tables_10k.jsonl  # prova veloce sul 10k
"""
import argparse
import time

from src.loader import iter_tables, table_id_of


def titolo_di(table):
    """referenceContext come testo su una riga (vuoto se manca)."""
    ctx = table.get("referenceContext")
    if not isinstance(ctx, str):
        return ""
    return " ".join(ctx.replace("_", " ").split())  # niente tab o a capo: romperebbero il file


def main():
    parser = argparse.ArgumentParser(description="Titoli delle pagine per la demo.")
    parser.add_argument("--input", default="data/raw/tables.tar.gz")
    parser.add_argument("--output", default="demo/titoli.tsv")
    args = parser.parse_args()

    inizio = time.time()
    n = senza_titolo = 0
    with open(args.output, "w", encoding="utf-8") as f:
        for table in iter_tables(args.input):
            titolo = titolo_di(table)
            if not titolo:
                senza_titolo += 1
            f.write(f"{table_id_of(table)}\t{titolo}\n")
            n += 1
            if n % 50000 == 0:
                print(f"  {n:,} tabelle lette...".replace(",", "."))
    print(f"Scritto {args.output}: {n:,} tabelle, {senza_titolo:,} senza titolo, "
          f"{time.time() - inizio:.0f} s".replace(",", "."))


if __name__ == "__main__":
    main()
