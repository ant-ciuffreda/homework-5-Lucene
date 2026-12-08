"""[Persona C - Valutazione] Test di correttezza di MergeList sul dataset di prova.

A cosa serve
------------
La consegna chiede di "testare la correttezza dell'algoritmo su un piccolo insieme di
tabelle, appositamente costruito". Questo file lo fa in automatico: confronta le risposte
dei programmi con le risposte giuste, calcolate a mano senza usare il codice.
Se un programma sbaglia, il test fallisce e dice quale query e quale caso difficile.

I file usati (tutti in data/test/)
----------------------------------
  tables_test.jsonl   le 11 tabelle di prova, nel formato del dataset Mentor
  casi.md             i 17 casi difficili che le tabelle mettono alla prova
  expected.json       le risposte giuste, calcolate a mano:
                        "colonne": i valori puliti di ognuna delle 17 colonne
                        "queries": 13 query, ognuna con la classifica attesa
                                   (colonna e numero di valori in comune, in ordine)

I sei controlli
---------------
  1. Brute force = a mano       le 13 classifiche del brute force sono uguali a quelle
                                calcolate a mano. Così si sa che il brute force è giusto.
  2. Loader = a mano            il loader (ruolo A) pulisce le 17 colonne come a mano.
  3. MergeList = a mano         le 13 classifiche di MergeList (ruolo B) sono uguali a
                                quelle calcolate a mano.
  4. MergeList = brute force    sulle stesse 13 query i due programmi danno la stessa classifica.
  5. Percorso completo          tabelle -> loader -> indice Lucene -> MergeList dà le
                                classifiche calcolate a mano.
  6. Tutte le combinazioni      MergeList = brute force con ogni colonna usata come query,
                                k = 1, 3, 5, 10, con e senza esclusione: 136 query
                                senza calcoli a mano (il brute force è verificato dal 1).

Nei controlli 3, 4 e 6 l'indice Lucene è costruito dalle colonne pulite a mano, non dal
loader: così MergeList si può verificare anche prima che il loader sia pronto.
Se manca qualcosa (il loader non ancora implementato, PyLucene non installato) i controlli
che ne hanno bisogno vengono saltati (skipped) con il motivo: non falliscono.

Come si lancia (dentro il container, dalla radice del repo)
------------------------------------------------------------
    python -m pytest tests/test_correctness.py -p no:warnings
Con -v si vede una riga per ogni controllo, con il nome della query (q01...q13).
"""
import json
from pathlib import Path

import pytest

from src.loader import Column

DATA = Path(__file__).resolve().parent.parent / "data" / "test"
EXPECTED = json.loads((DATA / "expected.json").read_text(encoding="utf-8"))
COLONNE = EXPECTED["colonne"]
QUERIES = EXPECTED["queries"]


# --- Funzioni di supporto -------------------------------------------------------------------

def colonne_attese():
    """Le colonne pulite a mano, come oggetti Column (stesso tipo prodotto dal loader)."""
    cols = []
    for col_id, values in COLONNE.items():
        table_id, col_idx = col_id.split("#")
        cols.append(Column(table_id=table_id, col_idx=int(col_idx), col_name="",
                           values=frozenset(values)))
    return cols


def parametri(q, columns_by_id):
    """Valori della query, k ed eventuale tabella da escludere, per una query di expected.json."""
    col = columns_by_id[q["query_col_id"]]
    exclude = col.table_id if q["exclude_query_table"] else None
    return col.values, q["k"], exclude


def classifica(results):
    """Riduce i risultati a [(col_id, overlap), ...]: è ciò che confrontiamo."""
    return [(r.col_id, r.overlap) for r in results]


def classifica_attesa(q):
    return [(e["col_id"], e["overlap"]) for e in q["expected"]]


def per_query(q):
    """Nome del test per ogni query: q01, q02, ..."""
    return q["id"]


# --- Preparazione (fixture): fatta una volta sola per tutto il file -------------------------

@pytest.fixture(scope="module")
def colonne_mano():
    return {c.col_id: c for c in colonne_attese()}


@pytest.fixture(scope="module")
def colonne_loader():
    from src.loader import iter_columns
    try:
        cols = list(iter_columns(str(DATA / "tables_test.jsonl")))
    except NotImplementedError:
        pytest.skip("loader.iter_columns non ancora implementato su questo branch (ruolo A)")
    return {c.col_id: c for c in cols}


def _apri_indice(columns, cartella):
    """Costruisce l'indice Lucene delle colonne date e restituisce (contesto, reader)."""
    pytest.importorskip("lucene")
    from src.indexer import build_index
    from src.mergelist import open_index
    build_index(columns, str(cartella))
    ctx = open_index(str(cartella))
    return ctx, ctx.__enter__()


@pytest.fixture(scope="module")
def reader_mano(colonne_mano, tmp_path_factory):
    """Indice costruito dalle colonne pulite a mano (non dipende dal loader)."""
    ctx, reader = _apri_indice(colonne_mano.values(), tmp_path_factory.mktemp("idx_mano"))
    yield reader
    ctx.__exit__(None, None, None)


@pytest.fixture(scope="module")
def reader_loader(colonne_loader, tmp_path_factory):
    """Indice costruito dalle colonne prodotte dal loader (tutto il percorso reale)."""
    ctx, reader = _apri_indice(colonne_loader.values(), tmp_path_factory.mktemp("idx_loader"))
    yield reader
    ctx.__exit__(None, None, None)


# --- 1. Brute force == classifiche a mano ---------------------------------------------------

@pytest.mark.parametrize("q", QUERIES, ids=per_query)
def test_bruteforce_uguale_a_mano(q, colonne_mano):
    from src.bruteforce import brute_force
    values, k, exclude = parametri(q, colonne_mano)
    ottenuto = classifica(brute_force(colonne_mano.values(), values, k, exclude))
    assert ottenuto == classifica_attesa(q), q["descrizione"]


# --- 2. Loader == colonne pulite a mano -----------------------------------------------------

def test_loader_stesse_colonne(colonne_loader):
    assert sorted(colonne_loader) == sorted(COLONNE), "il loader non trova le stesse 17 colonne"


@pytest.mark.parametrize("col_id", sorted(COLONNE))
def test_loader_uguale_a_mano(col_id, colonne_loader):
    assert col_id in colonne_loader, f"colonna {col_id} non trovata dal loader"
    assert sorted(colonne_loader[col_id].values) == sorted(COLONNE[col_id])


# --- 3. MergeList == classifiche a mano -----------------------------------------------------

@pytest.mark.parametrize("q", QUERIES, ids=per_query)
def test_mergelist_uguale_a_mano(q, colonne_mano, reader_mano):
    from src.mergelist import merge_list
    values, k, exclude = parametri(q, colonne_mano)
    ottenuto = classifica(merge_list(reader_mano, values, k, exclude))
    assert ottenuto == classifica_attesa(q), q["descrizione"]


# --- 4. MergeList == brute force ------------------------------------------------------------

@pytest.mark.parametrize("q", QUERIES, ids=per_query)
def test_mergelist_uguale_a_bruteforce(q, colonne_mano, reader_mano):
    from src.bruteforce import brute_force
    from src.mergelist import merge_list
    values, k, exclude = parametri(q, colonne_mano)
    assert (classifica(merge_list(reader_mano, values, k, exclude))
            == classifica(brute_force(colonne_mano.values(), values, k, exclude))), q["descrizione"]


# --- 5. Tutto il percorso: loader -> indice -> MergeList == classifiche a mano --------------

@pytest.mark.parametrize("q", QUERIES, ids=per_query)
def test_percorso_completo(q, colonne_loader, reader_loader):
    from src.mergelist import merge_list
    values, k, exclude = parametri(q, colonne_loader)
    ottenuto = classifica(merge_list(reader_loader, values, k, exclude))
    assert ottenuto == classifica_attesa(q), q["descrizione"]


# --- 6. MergeList == brute force su tutte le combinazioni (136 query automatiche) -----------

VALORI_K = [1, 3, 5, 10]
COMBINAZIONI = [(col_id, k, escludi)
                for col_id in sorted(COLONNE)
                for k in VALORI_K
                for escludi in (True, False)]


def per_combinazione(c):
    col_id, k, escludi = c
    return f"{col_id}-k{k}-{'escl' if escludi else 'noescl'}"


@pytest.mark.parametrize("combinazione", COMBINAZIONI, ids=per_combinazione)
def test_tutte_le_combinazioni(combinazione, colonne_mano, reader_mano):
    from src.bruteforce import brute_force
    from src.mergelist import merge_list
    col_id, k, escludi = combinazione
    col = colonne_mano[col_id]
    exclude = col.table_id if escludi else None
    assert (classifica(merge_list(reader_mano, col.values, k, exclude))
            == classifica(brute_force(colonne_mano.values(), col.values, k, exclude)))