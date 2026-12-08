"""
Le tabelle sono scritte qui sotto in forma leggibile (righe x colonne) e vengono
convertite nello STESSO formato JSON Lines del dataset Mentor (una tabella per riga),
così il loader le legge esattamente come le tabelle vere.

I testi delle celle sono scritti GREZZI, come li troverebbe il loader nel dataset:
nessuna pulizia qui (maiuscole, spazi, nulli, numeri restano come sono).
I risultati attesi (expected.json) si calcolano A MANO, non con questo script.
La spiegazione dei casi è in data/test/casi.md.

Come si scrivono le tabelle
----------------------------
Ogni tabella è una lista di righe; ogni riga è una lista di celle, da sinistra a destra.
La PRIMA riga contiene sempre i nomi delle colonne (intestazione): lo script la segna
da solo come intestazione, non serve scrivere niente di speciale.

Per le celle normali si scrive il testo tra virgolette: "Roma". Per tre situazioni
particolari del dataset vero si usano invece queste scritture:

    ""            Cella che ESISTE ma è vuota.
                  Nel file diventa una cella con type "EMPTY" e testo "".
                  Esempio: ["Napoli", "", "Campania"]   (anno mancante)

    MANCA         Cella che NON ESISTE proprio: nel file non viene scritta.
                  Succede nel dataset con le celle unite di Wikipedia, dove una cella
                  alta più righe compare una volta sola (caso 13).
                  Esempio: ["—", "2000", MANCA]   (la riga ha solo 2 celle)

    H("testo")    Cella di intestazione che si trova a metà tabella, non nella prima riga,
                  per esempio un sottotitolo di sezione. Nel file diventa una cella con
                  isHeader = true e type "HEADER", e il loader deve scartarla (caso 8).
                  Esempio: [H("Serie B"), H("Serie B")]

Uso (dalla radice del repo, dentro il container):
    python data/test/make_tables_test.py
"""

import json
from pathlib import Path

MANCA = None


class H(str):
    """Cella di intestazione (isHeader = true) fuori dalla prima riga."""


TABLES = [
    # (id tabella, pagina di origine, righe)
    ("t1", "Città", [                                   # casi 1, 2, 3, 4, 7, 9, 12, 13
        ["Città", "Anno", "Regione"],
        ["Roma", "1871", "Lazio"],
        ["Milano", "1861", "Lombardia"],
        ["ROMA", "1946", "Lazio"],
        ["—", "2000", MANCA],
        ["Napoli", "", "Campania"],
        ["Torino", "n/a", "Piemonte"],
    ]),
    ("t2", "Squadre", [                                 # casi 6, 7, 8, 14
        ["Squadra", "Città"],
        ["Lazio", "Roma"],
        ["Inter", "Milano"],
        [H("Serie B"), H("Serie B")],
        ["Bari", "Bari"],
    ]),
    ("t3", "Aeroporti", [                               # caso 1
        ["Codice", "Città"],
        ["FCO", "  roma "],
        ["MXP", "Milano"],
        ["NAP", "napoli"],
    ]),
    ("t4", "Unicode", [                                 # casi 6, 10
        ["Città"],
        ["Ｒｏｍａ"],
        ["Milano"],
        ["Torino"],
    ]),
    ("t5", "Nulli", [                                   # casi 3, 17
        ["Valore"],
        ["null"], ["N/A"], ["none"], ["NaN"], ["-"], [""],
        ["unknown"], ["TBD"], ["tba"],
        ["Torino"],
    ]),
    ("t6", "Capitali estere", [                         # caso 5
        ["Capitale"],
        ["Parigi"],
        ["Londra"],
        ["Berlino"],
    ]),
    ("t7", "Accenti", [                                 # caso 10b
        ["Città"],
        ["Nàpoli"],
        ["Milano"],
    ]),
    ("t8", "Viaggi", [                                  # casi 6, 14
        ["Partenza", "Arrivo"],
        ["Roma", "Milano"],
        ["Torino", "Roma"],
        ["Napoli", "Torino"],
    ]),
    ("t9", "Regioni", [                                 # casi 4, 9
        ["Regione", "Abitanti"],
        ["Lazio", "5700000"],
        ["Lombardia", "10000000"],
        ["Sicilia", "4800000"],
    ]),
    ("t10", "Gemellaggi", [                             # caso 6
        ["Città"],
        ["Roma"],
        ["Milano"],
    ]),
    ("t11", "Bandiere", [                               # casi 15, 16
        ["Città"],
        ["23x15px Roma"],
        ["23x16px Milano"],
        ["●"],
        ["● ●"],
        ["?"],
    ]),
]


def to_mentor(table_id, context, rows):
    """Converte una tabella leggibile in un oggetto con la struttura del dataset Mentor."""
    cells = []
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            if text is MANCA:
                continue                                  # cella unita: non esiste nei dati
            is_header = i == 0 or isinstance(text, H)
            if is_header:
                cell_type = "HEADER"
            elif text == "":
                cell_type = "EMPTY"
            else:
                cell_type = "TEXT"
            cells.append({
                "Coordinates": {"row": i, "column": j},
                "isHeader": is_header,
                "type": cell_type,
                "cleanedText": str(text),
                "innerHTML": str(text),
            })
    n_cols = max(len(row) for row in rows)
    return {
        "_id": {"$oid": table_id},
        "referenceContext": context,
        "maxDimensions": {"row": len(rows) - 1, "column": n_cols - 1},
        "keyColumn": 0,
        "cells": cells,
    }


def main():
    out = Path(__file__).with_name("tables_test.jsonl")
    with out.open("w", encoding="utf-8") as f:
        for table in TABLES:
            f.write(json.dumps(to_mentor(*table), ensure_ascii=False) + "\n")
    print(f"{len(TABLES)} tabelle scritte in {out}")


if __name__ == "__main__":
    main()