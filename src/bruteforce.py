"""[Persona C - Valutazione] Oracolo a forza bruta, senza Lucene.

Fa automaticamente quello che si fa a mano per calcolare expected.json:
per ogni colonna del dataset conta i valori in comune con la query
(intersezione di insiemi Python), poi ordina e taglia a k.
È lento (guarda tutte le colonne, anche quelle senza niente in comune) ma
semplice, quindi difficile da sbagliare: per questo si usa come riferimento.
Serve a:
  - verificare MergeList: stessi risultati, stesso ordine (tests/test_correctness.py);
  - confrontare i tempi negli esperimenti di efficienza.

CONTRATTO (lo stesso di mergelist.merge_list):
  - query_values: valori già puliti con loader.normalize_value; i duplicati contano una volta;
  - le colonne con overlap 0 non compaiono mai nel risultato;
  - con exclude_table si escludono TUTTE le colonne di quella tabella;
  - ordinamento con sort_key (da mergelist.py): overlap decrescente, a parità col_id
    crescente confrontato come testo ("t1#0" < "t10#0" < "t2#0");
  - al massimo k risultati.
  `columns` può essere una lista o un qualunque iterabile (anche un generatore che legge
  il dataset dal disco): le colonne vengono lette una volta sola, una alla volta.
"""
from typing import Iterable, List, Optional

from src.loader import Column
from src.mergelist import Result, sort_key


def brute_force(columns: Iterable[Column], query_values: Iterable[str], k: int,
                exclude_table: Optional[str] = None) -> List[Result]:
    # La query come insieme: i valori ripetuti contano una volta sola.
    query = set(query_values)
    if k <= 0 or not query:
        return []                                   # caso 12: query vuota -> nessun risultato

    risultati = []
    for col in columns:
        # Passo 2a: esclusione della tabella della query (caso 7).
        if exclude_table is not None and col.table_id == exclude_table:
            continue
        # Passo 1: quanti valori in comune? (& = intersezione tra insiemi)
        overlap = len(query & col.values)
        # Passo 2b: le colonne con 0 valori in comune non compaiono mai (caso 5).
        if overlap > 0:
            risultati.append(Result(col_id=col.col_id, table_id=col.table_id,
                                    col_name=col.col_name, overlap=overlap))

    # Passo 3: ordina con la stessa regola di MergeList (caso 6).
    risultati.sort(key=sort_key)
    # Passo 4: tieni le prime k (caso 11: se sono meno di k, le tiene tutte).
    return risultati[:k]
