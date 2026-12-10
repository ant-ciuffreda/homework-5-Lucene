"""[Persona B] Test di MergeList sugli esempi delle slide e su colonne casuali.

Uso (dentro il container, dalla radice del repo):  python -m pytest tests/test_mergelist.py -v

Gli esempi delle slide sono dati come INDICE INVERSO (valore -> colonne che lo contengono):
`columns_from_postings` ricostruisce le colonne da indicizzare. Ogni insieme Xn diventa la
colonna con table_id "Xn" e col_idx 0, quindi col_id "Xn#0".
"""
import random
from collections import defaultdict

import pytest

from src.indexer import SAMPLE_COLUMNS, build_index
from src.loader import Column
from src.mergelist import merge_list, merge_list_with_stats, open_index, sort_key, Result


def columns_from_postings(postings: dict) -> list:
    values = defaultdict(set)
    for value, sets in postings.items():
        for name in sets:
            values[name].add(value)
    return [Column(name, 0, name, frozenset(vals)) for name, vals in sorted(values.items())]


def columns_from_sets(sets: dict) -> list:
    return [Column(name, 0, name, frozenset(vals)) for name, vals in sorted(sets.items())]


def overlaps(results):
    return [(r.col_id.split("#")[0], r.overlap) for r in results]


@pytest.fixture
def make_reader(tmp_path):
    """Costruisce l'indice delle colonne date e restituisce un reader aperto."""
    opened = []

    def _make(columns):
        path = str(tmp_path / f"idx{len(opened)}")
        build_index(columns, path)
        ctx = open_index(path)
        opened.append(ctx)
        return ctx.__enter__()

    yield _make
    for ctx in opened:
        ctx.__exit__(None, None, None)


# --- Slide 19-23: Q = {Roma, La Spezia, Milano, Vienna} ------------------------------------

SLIDE_19 = {
    "roma": ["X1", "X2", "X4", "X11", "X31", "X45", "X73", "X74"],
    "la spezia": ["X1", "X22", "X34", "X35", "X36", "X73", "X83", "X92"],
    "milano": ["X1", "X5", "X6", "X9", "X11", "X40", "X45", "X73"],
}
QUERY_SLIDE = ["roma", "la spezia", "milano", "vienna"]


def test_esempio_slide_23(make_reader):
    reader = make_reader(columns_from_postings(SLIDE_19))
    results, stats = merge_list_with_stats(reader, QUERY_SLIDE, k=4)
    assert overlaps(results) == [("X1", 3), ("X73", 3), ("X11", 2), ("X45", 2)]
    assert stats["n_lists_read"] == 3       # vienna non è nel dizionario
    assert stats["n_missing"] == 1
    assert stats["n_postings_read"] == 24   # 8 + 8 + 8: MergeList legge le liste per intero
    assert stats["n_candidates"] == 18   # colonne distinte nelle tre liste


def test_top2_slide_23(make_reader):
    reader = make_reader(columns_from_postings(SLIDE_19))
    assert overlaps(merge_list(reader, QUERY_SLIDE, k=2)) == [("X1", 3), ("X73", 3)]


# --- Slide 55-56: esercizi 1 e 2, Q = {v2, v4, v5, v7} --------------------------------------

QUERY_ES = ["v2", "v4", "v5", "v7"]
ES_1 = {
    "X1": {"v3"},
    "X2": {"v1", "v2", "v3", "v5", "v6", "v8"},
    "X3": {"v1", "v2", "v3", "v6", "v8"},
    "X4": {"v1", "v2", "v4", "v5", "v6", "v7", "v8"},
}
ES_2 = {
    "X1": {"v3", "v4", "v5", "v7", "v8"},
    "X2": {"v1", "v4", "v5", "v6", "v7"},
    "X3": {"v2", "v4", "v7"},
    "X4": {"v2", "v4", "v5", "v7"},
}


def test_esercizio_1(make_reader):
    reader = make_reader(columns_from_sets(ES_1))
    results, stats = merge_list_with_stats(reader, QUERY_ES, k=10)
    # X1 ha overlap 0: non viene restituita (contratto con C)
    assert overlaps(results) == [("X4", 4), ("X2", 2), ("X3", 1)]
    assert stats["n_postings_read"] == 7    # costo di MergeList: v2(3) + v4(1) + v5(2) + v7(1)


def test_esercizio_2_pareggio(make_reader):
    reader = make_reader(columns_from_sets(ES_2))
    results, stats = merge_list_with_stats(reader, QUERY_ES, k=10)
    assert overlaps(results) == [("X4", 4), ("X1", 3), ("X2", 3), ("X3", 3)]
    assert stats["n_postings_read"] == 13   # v2(2) + v4(4) + v5(3) + v7(4)
    # pareggio sul confine della top-k: vince il col_id minore
    assert overlaps(merge_list(reader, QUERY_ES, k=2)) == [("X4", 4), ("X1", 3)]


# --- Regole del contratto ---------------------------------------------------------------------

def test_esclusione_tabella_query(make_reader):
    reader = make_reader(SAMPLE_COLUMNS)
    query = ["roma", "milano", "napoli", "torino"]  # = colonna citta_italia#0
    con = merge_list(reader, query, k=10)
    assert con[0] == Result("citta_italia#0", "citta_italia", "citta", 4)  # auto-match
    senza, stats = merge_list_with_stats(reader, query, k=10, exclude_table="citta_italia")
    assert [(r.col_id, r.overlap) for r in senza] == [("squadre#0", 3), ("aeroporti#2", 2)]
    assert stats["n_excluded"] == 1


def test_esclusione_tabella_inesistente(make_reader):
    reader = make_reader(SAMPLE_COLUMNS)
    assert len(merge_list(reader, ["roma"], k=10, exclude_table="non_esiste")) == 3


def test_duplicati_e_vuoti_nella_query(make_reader):
    reader = make_reader(SAMPLE_COLUMNS)
    results, stats = merge_list_with_stats(reader, ["roma", "roma", "", None, "bergamo"], k=1)
    assert results == [Result("aeroporti#2", "aeroporti", "citta", 2)]
    assert stats["n_query_values"] == 2


def test_query_senza_match_e_k_zero(make_reader):
    reader = make_reader(SAMPLE_COLUMNS)
    assert merge_list(reader, ["parigi", "londra"], k=5) == []
    assert merge_list(reader, ["roma"], k=0) == []
    assert merge_list(reader, [], k=5) == []


def test_col_id_ordinato_come_stringa(make_reader):
    # "t#10" < "t#2" nel confronto tra stringhe: regola concordata con C
    cols = [Column("t", 2, "a", frozenset({"x"})), Column("t", 10, "b", frozenset({"x"}))]
    reader = make_reader(cols)
    assert [r.col_id for r in merge_list(reader, ["x"], k=2)] == ["t#10", "t#2"]


# --- Confronto con un oracolo locale su colonne casuali --------------------------------------

def _oracolo(columns, query, k, exclude_table=None):
    """Brute force minimale, solo per questo test (quello ufficiale è di C)."""
    q = set(query)
    res = [Result(c.col_id, c.table_id, c.col_name, len(q & c.values)) for c in columns
           if c.values and c.table_id != exclude_table and q & c.values]
    return sorted(res, key=sort_key)[:k]


@pytest.mark.parametrize("seed", range(5))
def test_casuale_uguale_a_oracolo(make_reader, seed):
    rnd = random.Random(seed)
    universe = [f"v{i}" for i in range(40)]
    columns = [Column(f"t{t}", c, f"c{c}", frozenset(rnd.sample(universe, rnd.randint(0, 15))))
               for t in range(12) for c in range(rnd.randint(1, 4))]
    reader = make_reader(columns)
    for _ in range(20):
        query = rnd.sample(universe + ["assente"], rnd.randint(1, 12))
        k = rnd.choice([1, 3, 5, 10, 50])
        exclude = rnd.choice([None, "t0", "t5"])
        assert merge_list(reader, query, k, exclude) == _oracolo(columns, query, k, exclude)


def test_pareggi_letti_con_doc_values(make_reader):
    # 30 colonne a pari merito: i campi memorizzati si leggono solo per i k risultati
    cols = [Column(f"t{i}", 0, "c", frozenset({"x"})) for i in range(30)]
    reader = make_reader(cols)
    results, stats = merge_list_with_stats(reader, ["x"], k=3)
    assert [r.col_id for r in results] == ["t0#0", "t1#0", "t10#0"]   # ordine delle stringhe
    assert stats["n_tie_candidates"] == 30
    assert stats["n_stored_read"] == 3
