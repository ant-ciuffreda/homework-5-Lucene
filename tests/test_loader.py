"""[Persona A] Test del loader. Non usano PyLucene: girano anche fuori dal container."""
import io
import json
import tarfile

import pytest

from src.loader import iter_columns, iter_tables, normalize_value, table_to_columns


def cell(row, col, text, header=False, type_=None):
    return {"Coordinates": {"row": row, "column": col}, "isHeader": header,
            "type": type_ or ("HEADER" if header else ("EMPTY" if text == "" else "TEXT")),
            "cleanedText": text, "innerHTML": f"<td>{text}</td>"}


# Tabella costruita con le trappole viste nel campione reale.
TABLE_1 = {
    "_id": {"$oid": "t1"},
    "maxDimensions": {"row": 4, "column": 2},
    "cells": [
        cell(0, 0, "City", header=True), cell(0, 1, "Country", header=True),
        cell(0, 2, "Population", header=True),
        cell(1, 0, "Roma"), cell(1, 1, "Italy"), cell(1, 2, "2,873,000"),
        cell(2, 0, "  ROMA "), cell(2, 1, "—"), cell(2, 2, "n/a"),
        # header fuori dalla riga 0 (prima colonna di una riga di sottotitolo)
        cell(3, 0, "Capitals", header=True), cell(3, 1, "Italy"),
        # riga 4: cella della colonna 1 mancante (cella unita)
        cell(4, 0, "New York"), cell(4, 2, ""),
    ],
}
TABLE_2 = {"_id": {"$oid": "t2"}, "maxDimensions": {"row": 1, "column": 0},
           "cells": [cell(0, 0, "Name", header=True), cell(1, 0, "Paris")]}


@pytest.mark.parametrize("raw, expected", [
    ("  New   York ", "new york"),
    ("ROMA", "roma"),
    ("Roma ", "roma"),          # spazio non separabile -> NFKC
    ("ﬁle", "file"),                 # legatura -> NFKC
    ("", None), ("   ", None), ("—", None), ("–", None), ("-", None),
    ("NULL", None), ("None", None), ("NaN", None), ("N/A", None), (None, None),
    ("1990", None), ("-3", None), ("1,234", None), ("1.234.567", None),
    ("3.14", None), ("12,5%", None), ("１２", None),   # cifre a larghezza piena
    ("3-1", "3-1"), ("12/05/1990", "12/05/1990"), ("$5", "$5"), ("5 km", "5 km"),
    # trovati da A sui valori più frequenti del campione 10k (notebooks/top_values.py)
    ("23x15px France", "france"), ("23x16px Switzerland", "switzerland"),
    ("20px Rome", "rome"), ("23x15px", None),        # icona senza testo
    ("●", None), ("● ●", None), ("?", None),         # nessuna lettera né cifra
    ("Unknown", None), ("TBD", None), ("tba", None),
    ("AT&T", "at&t"), ("C++", "c++"), ("QF", "qf"), ("1r", "1r"),
])
def test_normalize_value(raw, expected):
    assert normalize_value(raw) == expected


def test_table_to_columns_traps():
    cols = {c.col_idx: c for c in table_to_columns(TABLE_1)}
    assert set(cols) == {0, 1, 2}
    assert cols[0].col_id == "t1#0"
    assert cols[0].col_name == "City"           # prima header dall'alto, non "Capitals"
    assert cols[0].values == {"roma", "new york"}  # duplicati e header fuori riga 0 esclusi
    assert cols[1].values == {"italy"}          # "—" nullo, cella mancante ignorata
    assert cols[2].values == frozenset()        # solo numeri e nulli: colonna vuota ma presente


def test_column_without_header():
    t = {"_id": {"$oid": "t3"}, "cells": [cell(0, 0, "a"), cell(1, 0, "b")]}
    (c,) = table_to_columns(t)
    assert c.col_name == "" and c.values == {"a", "b"}


def _write_jsonl(path, tables):
    path.write_text("\n".join(json.dumps(t) for t in tables) + "\n\n", encoding="utf-8")


def test_iter_columns_jsonl_and_limit(tmp_path):
    p = tmp_path / "tables.jsonl"
    _write_jsonl(p, [TABLE_1, TABLE_2])
    assert [c.col_id for c in iter_columns(str(p))] == ["t1#0", "t1#1", "t1#2", "t2#0"]
    assert [c.col_id for c in iter_columns(str(p), limit=1)] == ["t1#0", "t1#1", "t1#2"]
    assert len(list(iter_tables(str(p), limit=0))) == 0


def test_iter_columns_targz_streaming(tmp_path):
    data = ("\n".join(json.dumps(t) for t in [TABLE_1, TABLE_2]) + "\n").encode()
    p = tmp_path / "tables.tar.gz"
    with tarfile.open(p, "w:gz") as tar:
        info = tarfile.TarInfo("tables.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    assert [c.col_id for c in iter_columns(str(p))] == ["t1#0", "t1#1", "t1#2", "t2#0"]


def test_invalid_json_reports_line(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text(json.dumps(TABLE_2) + "\n{rotto\n", encoding="utf-8")
    with pytest.raises(ValueError, match="riga 2"):
        list(iter_tables(str(p)))
