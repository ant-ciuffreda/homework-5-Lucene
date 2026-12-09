"""[Persona B - Lucene] Algoritmo MergeList (baseline del paper JOSIE, Zhu et al. SIGMOD 2019).

CONTRATTO (confermato con C, lun 7/12):
    merge_list(reader, query_values, k, exclude_table=None) -> list[Result]
    - ordinamento: overlap decrescente, a parità col_id crescente CONFRONTATO COME STRINGA
      ("t1#10" < "t1#2"): è la stessa chiave `sort_key` usata da brute_force;
    - le colonne con overlap 0 non vengono mai restituite (MergeList non le incontra mai);
    - query_values deve essere già normalizzato con loader.normalize_value: qui si tolgono
      solo i duplicati e i valori vuoti/None.

Algoritmo (nomi come nella slide 20 di "id-04-source-discovery"):
    1. set2count = {}                        hash map: doc id interno Lucene -> |Q ∩ X|
    2. per ogni valore distinto q della query:
           controllo nel dizionario: la posting list di q esiste?   (None = q assente)
           se esiste, leggo TUTTA la posting list e incremento set2count[X] per ogni X
    3. tolgo le colonne della tabella query (exclude_table)
    4. ordino per conteggio e restituisco le k colonne migliori;
       i campi memorizzati (col_id, table_id, col_name) si leggono SOLO per i candidati
       che possono entrare nella top-k, non per tutti i candidati incontrati.

Il conteggio coincide con |Q ∩ X| perché ogni valore compare una sola volta per colonna
(l'indexer scrive un termine per valore DISTINTO) e Q è un insieme.

Costo (slide 24): somma dei tempi di lettura delle posting list dei token di Q presenti nel
dizionario. `merge_list_with_stats` restituisce anche le grandezze che lo misurano.

Uso da riga di comando (dentro il container, dalla radice del repo):
    python -m src.indexer                               # crea indexes/sample
    python -m src.mergelist roma milano torino          # top-k sull'indice di prova
    python -m src.mergelist --index-dir indexes/tables_10k --k 5 --exclude <table_id> v1 v2 ...
"""
import argparse
import heapq
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple

from src import lucene_env
from src.indexer import FIELD_COL_ID, FIELD_COL_NAME, FIELD_TABLE_ID, FIELD_VAL


@dataclass(frozen=True)
class Result:
    col_id: str
    table_id: str
    col_name: str
    overlap: int


def sort_key(result: Result) -> tuple:
    """Ordine dei risultati, uguale per merge_list e brute_force: overlap desc, col_id asc."""
    return (-result.overlap, result.col_id)


@contextmanager
def open_index(index_dir: str):
    """Apre l'indice in sola lettura: `with open_index("indexes/sample") as reader: ...`

    Il reader va aperto UNA volta e riusato per tutte le query: così il tempo misurato
    è quello dell'algoritmo, non quello di apertura dell'indice.
    """
    lucene_env.init()
    from java.nio.file import Paths
    from org.apache.lucene.index import DirectoryReader
    from org.apache.lucene.store import FSDirectory

    directory = FSDirectory.open(Paths.get(index_dir))
    reader = DirectoryReader.open(directory)
    try:
        yield reader
    finally:
        reader.close()
        directory.close()


def merge_list(reader, query_values: Iterable[str], k: int,
               exclude_table: Optional[str] = None) -> List[Result]:
    """Top-k colonne per overlap con la query. Vedi il CONTRATTO in cima al file."""
    results, _ = merge_list_with_stats(reader, query_values, k, exclude_table)
    return results


def merge_list_with_stats(reader, query_values: Iterable[str], k: int,
                          exclude_table: Optional[str] = None) -> Tuple[List[Result], dict]:
    """Come merge_list, ma restituisce anche le misure del costo (per gli esperimenti di C):

    n_query_values   |Q| dopo la rimozione dei duplicati
    n_lists_read     posting list lette = valori di Q presenti nel dizionario
    n_missing        valori di Q assenti dal dizionario (nessuna lista da leggere)
    n_postings_read  elementi letti in totale = somma delle lunghezze delle liste lette
    n_candidates     colonne distinte incontrate (dimensione finale di set2count)
    n_excluded       candidati scartati perché appartengono alla tabella query
    n_stored_read    documenti di cui sono stati letti i campi memorizzati (al più k con i doc values)
    n_tie_candidates candidati con overlap >= soglia, ordinati per pareggio (letture di ordinali)
    seconds_lists    tempo di lettura delle posting list (il costo della slide 24)
    seconds_total    tempo totale della query
    """
    lucene_env.init()
    from org.apache.lucene.index import MultiTerms
    from org.apache.lucene.search import DocIdSetIterator
    from org.apache.lucene.util import BytesRef

    no_more_docs = DocIdSetIterator.NO_MORE_DOCS
    t_start = time.perf_counter()

    query = {v for v in query_values if v}  # Q è un insieme: i duplicati non contano due volte

    # 1-2. set2count: per ogni token di Q, controllo nel dizionario e lettura dell'intera lista
    set2count: Dict[int, int] = {}
    n_lists_read = n_missing = n_postings_read = 0
    for value in query:
        postings = MultiTerms.getTermPostingsEnum(reader, FIELD_VAL, BytesRef(value))
        if postings is None:  # il token non è nel dizionario: nessuna lista da leggere
            n_missing += 1
            continue
        n_lists_read += 1
        doc_id = postings.nextDoc()
        while doc_id != no_more_docs:
            set2count[doc_id] = set2count.get(doc_id, 0) + 1
            n_postings_read += 1
            doc_id = postings.nextDoc()
    t_lists = time.perf_counter()
    n_candidates = len(set2count)

    # 3. esclusione della tabella query: i suoi doc id si ricavano dalla posting list del
    #    campo table_id (indicizzato), senza leggere i campi memorizzati dei candidati
    n_excluded = 0
    if exclude_table is not None:
        for doc_id in _doc_ids(reader, FIELD_TABLE_ID, exclude_table):
            if set2count.pop(doc_id, None) is not None:
                n_excluded += 1

    # 4. top-k con lettura dei campi memorizzati solo per i candidati necessari
    results, n_stored_read, n_tie_candidates = _top_k(reader, set2count, k)

    stats = {
        "n_query_values": len(query),
        "n_lists_read": n_lists_read,
        "n_missing": n_missing,
        "n_postings_read": n_postings_read,
        "n_candidates": n_candidates,
        "n_excluded": n_excluded,
        "n_stored_read": n_stored_read,
        "n_tie_candidates": n_tie_candidates,
        "seconds_lists": t_lists - t_start,
        "seconds_total": time.perf_counter() - t_start,
    }
    return results, stats


def _doc_ids(reader, field: str, value: str) -> List[int]:
    """Doc id interni della posting list di `value` nel campo `field` ([] se assente)."""
    from org.apache.lucene.index import MultiTerms
    from org.apache.lucene.search import DocIdSetIterator
    from org.apache.lucene.util import BytesRef

    postings = MultiTerms.getTermPostingsEnum(reader, field, BytesRef(value))
    if postings is None:
        return []
    ids = []
    doc_id = postings.nextDoc()
    while doc_id != DocIdSetIterator.NO_MORE_DOCS:
        ids.append(doc_id)
        doc_id = postings.nextDoc()
    return ids


def _top_k(reader, set2count: Dict[int, int], k: int) -> Tuple[List[Result], int, int]:
    """Ordina i candidati per (overlap desc, col_id asc) e restituisce i primi k.

    Soglia = k-esimo overlap più alto: chi sta sotto non può entrare nella top-k.
    Per i candidati con overlap >= soglia il col_id serve solo a risolvere i pareggi, e con
    query corte possono essere migliaia (es. 34.330 sulla query q032 degli esperimenti di C).
    Leggere i loro campi memorizzati costa ~8 microsecondi l'uno; per questo il col_id è anche
    un SortedDocValuesField: il suo ORDINALE ha lo stesso ordine della stringa (byte UTF-8 =
    ordine dei code point = confronto tra str in Python) e si legge in ~1 microsecondo.
    I campi memorizzati si leggono solo per i k risultati finali.
    Indice costruito prima dei doc values: si torna alla lettura dei campi memorizzati.
    Restituisce (risultati, documenti con campi memorizzati letti, candidati con overlap >= soglia).
    """
    from org.apache.lucene.index import MultiDocValues

    if k <= 0 or not set2count:
        return [], 0, 0
    threshold = heapq.nlargest(k, set2count.values())[-1]
    # I doc values si leggono solo in avanti: doc id in ordine crescente
    candidates = sorted(doc_id for doc_id, count in set2count.items() if count >= threshold)
    stored = reader.storedFields()

    ordinals = MultiDocValues.getSortedValues(reader, FIELD_COL_ID)
    if ordinals is None:  # indice senza doc values: vecchio metodo, legge tutti i candidati
        results = [_result(stored, doc_id, set2count[doc_id]) for doc_id in candidates]
        results.sort(key=sort_key)
        return results[:k], len(results), len(candidates)

    keyed = []
    for doc_id in candidates:
        ordinals.advanceExact(doc_id)
        keyed.append((-set2count[doc_id], ordinals.ordValue(), doc_id))
    keyed.sort()
    top = [_result(stored, doc_id, -neg) for neg, _, doc_id in keyed[:k]]
    return top, len(top), len(candidates)


def _result(stored, doc_id: int, overlap: int) -> Result:
    doc = stored.document(doc_id)
    return Result(col_id=str(doc.get(FIELD_COL_ID)), table_id=str(doc.get(FIELD_TABLE_ID)),
                  col_name=str(doc.get(FIELD_COL_NAME) or ""), overlap=overlap)


def main():
    parser = argparse.ArgumentParser(description="Top-k colonne joinabili con MergeList.")
    parser.add_argument("values", nargs="+", help="valori della colonna query (già normalizzati)")
    parser.add_argument("--index-dir", default="indexes/sample")
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--exclude", default=None, help="table_id da escludere (tabella query)")
    args = parser.parse_args()

    with open_index(args.index_dir) as reader:
        results, stats = merge_list_with_stats(reader, args.values, args.k, args.exclude)
    for rank, r in enumerate(results, start=1):
        print(f"{rank:>3}. overlap={r.overlap:<4} {r.col_id:<40} {r.col_name}")
    print()
    for key, value in stats.items():
        print(f"{key:>16}: {value:.4f}" if isinstance(value, float) else f"{key:>16}: {value}")


if __name__ == "__main__":
    main()
