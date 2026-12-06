"""[Persona B] Test dell'indexer sulle colonne di prova scritte a mano.

Uso (dentro il container, dalla radice del repo):  python -m pytest tests/test_indexer.py -v
"""
import pytest

from src.indexer import SAMPLE_COLUMNS, build_index, posting_list


@pytest.fixture(scope="module", params=[False, True], ids=["default", "simpletext"])
def index(tmp_path_factory, request):
    path = str(tmp_path_factory.mktemp("idx"))
    stats = build_index(SAMPLE_COLUMNS, path, simpletext=request.param)
    return path, stats


def test_conteggi(index):
    _, stats = index
    assert stats["n_docs"] == 4             # 5 colonne, una vuota viene scartata
    assert stats["n_skipped_empty"] == 1
    assert stats["n_postings"] == 4 + 4 + 3 + 3
    assert stats["size_bytes"] > 0


def test_posting_list_valore_comune(index):
    path, _ = index
    assert sorted(posting_list(path, "roma")) == ["aeroporti#2", "citta_italia#0", "squadre#0"]


def test_posting_list_valore_raro(index):
    path, _ = index
    assert posting_list(path, "bergamo") == ["aeroporti#2"]


def test_valore_assente(index):
    path, _ = index
    assert posting_list(path, "parigi") == []


def test_valore_troppo_lungo_scartato(tmp_path):
    from src.indexer import MAX_TERM_BYTES
    from src.loader import Column
    enorme = "x" * (MAX_TERM_BYTES + 1)
    cols = [Column("t", 0, "c", frozenset({"ok", enorme})), Column("t", 1, "c", frozenset({enorme}))]
    stats = build_index(cols, str(tmp_path / "idx"))
    assert stats["n_docs"] == 1            # la seconda colonna resta vuota e viene scartata
    assert stats["n_skipped_long"] == 2
    assert stats["n_skipped_empty"] == 1
    assert posting_list(str(tmp_path / "idx"), "ok") == ["t#0"]


def test_match_esatto_senza_analyzer(index):
    # StringField: "Roma" (maiuscolo) NON trova "roma". La normalizzazione è compito del loader.
    path, _ = index
    assert posting_list(path, "Roma") == []
