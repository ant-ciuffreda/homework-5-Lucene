"""[Persona C - Valutazione] Oracolo a forza bruta, senza Lucene.

Calcola |Q ∩ X| per OGNI colonna con le intersezioni di insiemi Python.
Serve a verificare MergeList (stessi risultati, stesso ordinamento) e come
termine di confronto negli esperimenti di efficienza.

CONTRATTO: stessa firma logica e stesso ordinamento di mergelist.merge_list.
"""
from typing import Iterable, List, Optional

from src.loader import Column
from src.mergelist import Result


def brute_force(columns: List[Column], query_values: Iterable[str], k: int,
                exclude_table: Optional[str] = None) -> List[Result]:
    raise NotImplementedError
