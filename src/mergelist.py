"""[Persona B - Lucene] Algoritmo MergeList (baseline del paper JOSIE, Zhu et al. SIGMOD 2019).

CONTRATTO:
    merge_list(reader, query_values, k, exclude_table=None) -> list[Result]
    ordinati per overlap decrescente (a parità: col_id crescente, per risultati deterministici).

Algoritmo:
    1. counts = {}                                   (doc id interno Lucene -> contatore)
    2. per ogni valore distinto q della query:
           leggi TUTTA la posting list di q nel campo "val"
           (MultiTerms.getTermPostingsEnum; None se q non è indicizzato)
           per ogni doc nella lista: counts[doc] += 1
    3. scarta le colonne della tabella query (exclude_table)
    4. prendi i k doc con contatore più alto (heapq.nlargest)
    5. SOLO per questi k leggi i campi memorizzati (col_id, col_name...)

Il contatore coincide con |Q ∩ X| perché ogni valore compare una sola volta per colonna.
"""
from dataclasses import dataclass
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class Result:
    col_id: str
    table_id: str
    col_name: str
    overlap: int


def merge_list(reader, query_values: Iterable[str], k: int,
               exclude_table: Optional[str] = None) -> List[Result]:
    raise NotImplementedError
