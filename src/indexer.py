"""[Persona B - Lucene] Costruzione dell'indice inverso valore -> colonne.

Schema del documento Lucene (1 documento = 1 colonna):
    col_id    StringField, Store.YES   "<table_id>#<col_idx>"
    table_id  StringField, Store.YES   per escludere la tabella della query
    col_name  StoredField              solo da mostrare nei risultati
    n_values  StoredField              |X|, utile per statistiche/esperimenti
    val       StringField, Store.NO    UN campo per OGNI valore distinto (multi-valued)

Riferimenti slide (PDF Lucene): pag. 10-11, 14-17, 19, 30, 34 (SimpleTextCodec per debug).
"""
from typing import Iterable

from src.loader import Column


def build_index(columns: Iterable[Column], index_dir: str) -> dict:
    """Indicizza le colonne e restituisce statistiche (n_docs, secondi, dimensione su disco).

    TODO: lucene_env.init(), IndexWriter con OpenMode.CREATE, addDocument per colonna, commit.
    Saltare le colonne con values vuoto.
    """
    raise NotImplementedError
