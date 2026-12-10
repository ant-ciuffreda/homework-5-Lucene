"""[Persona B - Lucene] Costruzione dell'indice inverso valore -> colonne.

Schema del documento Lucene (1 documento = 1 colonna):
    col_id    StringField, Store.YES   "<table_id>#<col_idx>"  (chiave univoca della colonna)
    table_id  StringField, Store.YES   serve a escludere la tabella della query
    col_name  StoredField              solo da mostrare nei risultati (non ricercabile)
    n_values  StoredField              |X|, utile per statistiche ed esperimenti
    val       StringField, Store.NO    UN campo per OGNI valore distinto (multi-valued)

Perché StringField per `val`: il valore viene indicizzato come UN UNICO termine, senza analyzer
(niente tokenizzazione, niente stemming). "New York" resta il termine "new york": è il
comportamento giusto per un join di uguaglianza (slide PDF Lucene pag. 14-16).
Perché Store.NO per `val`: i valori servono solo nell'indice inverso (posting list);
memorizzarli raddoppierebbe la dimensione dell'indice senza utilità.

Uso da riga di comando (dentro il container, dalla radice del repo):
    python -m src.indexer                 # indice di prova in indexes/sample
    python -m src.indexer --simpletext    # stesso indice in formato testuale leggibile
    python -m src.indexer --input data/raw/tables_10k.jsonl      # indice in indexes/tables_10k
    python -m src.indexer --input data/raw/tables.tar.gz         # dataset completo, in streaming

Con --input le metriche vengono aggiunte a results/index_metrics.csv (grafico di scalabilità).
Attenzione: seconds_add comprende anche la lettura del JSON e la normalizzazione del loader,
perché le colonne arrivano da un iteratore consumato durante l'indicizzazione.
"""
import argparse
import os
import shutil
import time
from typing import Iterable

from src import lucene_env
from src.loader import Column

FIELD_COL_ID = "col_id"
FIELD_TABLE_ID = "table_id"
FIELD_COL_NAME = "col_name"
FIELD_N_VALUES = "n_values"
FIELD_VAL = "val"

# Lucene rifiuta i termini più lunghi di 32766 byte (IndexWriter.MAX_TERM_LENGTH):
# una sola cella con un testo enorme farebbe fallire l'intera indicizzazione.
MAX_TERM_BYTES = 32766


def build_index(columns: Iterable[Column], index_dir: str,
                simpletext: bool = False, force_merge: bool = True) -> dict:
    """Indicizza le colonne in `index_dir` (sovrascrivendolo) e restituisce le statistiche.

    simpletext:  usa SimpleTextCodec, che scrive l'indice in file di testo leggibili.
                 Solo per debug e per mostrare le posting list: è lento e occupa molto spazio.
    force_merge: unisce tutti i segmenti in uno solo alla fine. Rende l'indice più compatto
                 e i tempi di MergeList più stabili da un esperimento all'altro.
    """
    lucene_env.init()
    from java.nio.file import Paths
    from org.apache.lucene.document import (Document, Field, SortedDocValuesField, StoredField,
                                            StringField)
    from org.apache.lucene.index import IndexWriter, IndexWriterConfig
    from org.apache.lucene.store import FSDirectory
    from org.apache.lucene.util import BytesRef

    shutil.rmtree(index_dir, ignore_errors=True)

    config = IndexWriterConfig()  # l'analyzer di default non viene usato: StringField non è analizzato
    config.setOpenMode(IndexWriterConfig.OpenMode.CREATE)
    config.setRAMBufferSizeMB(256.0)  # buffer più grande = meno flush su disco = indicizzazione più veloce
    if simpletext:
        from org.apache.lucene.codecs.simpletext import SimpleTextCodec
        config.setCodec(SimpleTextCodec())
        config.setUseCompoundFile(False)  # file separati per tipo, così si leggono uno per uno

    directory = FSDirectory.open(Paths.get(index_dir))
    writer = IndexWriter(directory, config)

    n_docs = n_postings = n_skipped_empty = n_skipped_long = 0
    t_start = time.perf_counter()
    try:
        for col in columns:
            values = [v for v in col.values if len(v.encode("utf-8")) <= MAX_TERM_BYTES]
            n_skipped_long += len(col.values) - len(values)
            if not values:
                n_skipped_empty += 1  # colonna senza valori validi: non potrà mai essere joinabile
                continue
            doc = Document()
            doc.add(StringField(FIELD_COL_ID, col.col_id, Field.Store.YES))
            # Stesso col_id anche come doc values ordinati: MergeList risolve i pareggi con l'ordinale
            # (stesso ordine della stringa) senza leggere i campi memorizzati di ogni candidato.
            doc.add(SortedDocValuesField(FIELD_COL_ID, BytesRef(col.col_id)))
            doc.add(StringField(FIELD_TABLE_ID, col.table_id, Field.Store.YES))
            doc.add(StoredField(FIELD_COL_NAME, col.col_name or ""))
            doc.add(StoredField(FIELD_N_VALUES, str(len(values))))
            for value in values:
                doc.add(StringField(FIELD_VAL, value, Field.Store.NO))
            writer.addDocument(doc)
            n_docs += 1
            n_postings += len(values)
        t_added = time.perf_counter()
        if force_merge:
            writer.forceMerge(1)
        writer.commit()
    finally:
        writer.close()
        directory.close()
    t_end = time.perf_counter()

    return {
        "index_dir": index_dir,
        "n_docs": n_docs,                    # colonne indicizzate
        "n_skipped_empty": n_skipped_empty,  # colonne scartate perché vuote
        "n_skipped_long": n_skipped_long,    # valori scartati perché oltre MAX_TERM_BYTES
        "n_postings": n_postings,            # somma dei valori distinti = elementi delle posting list
        "seconds_add": round(t_added - t_start, 3),
        "seconds_total": round(t_end - t_start, 3),
        "size_bytes": dir_size(index_dir),
    }


def dir_size(path: str) -> int:
    """Dimensione su disco dell'indice, in byte."""
    return sum(os.path.getsize(os.path.join(root, f))
               for root, _, files in os.walk(path) for f in files)


def posting_list(index_dir: str, value: str) -> list:
    """Restituisce i col_id delle colonne che contengono `value`: è la posting list del termine.

    Serve per il debug e per i test; MergeList legge le posting list allo stesso modo.
    """
    lucene_env.init()
    from java.nio.file import Paths
    from org.apache.lucene.index import DirectoryReader, MultiTerms
    from org.apache.lucene.search import DocIdSetIterator
    from org.apache.lucene.store import FSDirectory
    from org.apache.lucene.util import BytesRef

    directory = FSDirectory.open(Paths.get(index_dir))
    reader = DirectoryReader.open(directory)
    try:
        postings = MultiTerms.getTermPostingsEnum(reader, FIELD_VAL, BytesRef(value))
        if postings is None:  # il valore non compare in nessuna colonna
            return []
        stored = reader.storedFields()
        result = []
        doc_id = postings.nextDoc()
        while doc_id != DocIdSetIterator.NO_MORE_DOCS:
            result.append(str(stored.document(doc_id).get(FIELD_COL_ID)))
            doc_id = postings.nextDoc()
        return result
    finally:
        reader.close()
        directory.close()


# Colonne di prova scritte a mano: permettono di sviluppare e testare l'indexer
# senza aspettare loader.py e il dataset Mentor.
SAMPLE_COLUMNS = [
    Column("citta_italia", 0, "citta", frozenset({"roma", "milano", "napoli", "torino"})),
    Column("citta_italia", 1, "regione", frozenset({"lazio", "lombardia", "campania", "piemonte"})),
    Column("squadre", 0, "sede", frozenset({"roma", "milano", "torino"})),
    Column("aeroporti", 2, "citta", frozenset({"roma", "milano", "bergamo"})),
    Column("vuota", 0, "note", frozenset()),
]


METRICS_CSV = "results/index_metrics.csv"


def save_metrics(stats: dict, input_path: str, limit, path: str = METRICS_CSV) -> None:
    """Aggiunge una riga al CSV delle metriche dell'indice (grafico di scalabilità)."""
    import csv
    import datetime
    row = {"timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
           "input": input_path, "limit": limit if limit is not None else ""}
    row.update(stats)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new_file = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n")
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description="Costruisce un indice e ne mostra le statistiche.")
    parser.add_argument("--input", default=None,
                        help="file del dataset (.jsonl o .tar.gz); senza: colonne di prova")
    parser.add_argument("--limit", type=int, default=None, help="indicizza solo le prime N tabelle")
    parser.add_argument("--index-dir", default=None,
                        help="default: indexes/sample oppure indexes/<nome del file di input>")
    parser.add_argument("--simpletext", action="store_true", help="indice in formato testuale leggibile")
    args = parser.parse_args()

    if args.input is None:
        columns, index_dir = SAMPLE_COLUMNS, args.index_dir or "indexes/sample"
    else:
        from src.loader import iter_columns
        columns = iter_columns(args.input, args.limit)
        name = os.path.basename(args.input).split(".")[0]
        if args.limit is not None:
            name += f"_{args.limit}"
        index_dir = args.index_dir or f"indexes/{name}"

    stats = build_index(columns, index_dir, simpletext=args.simpletext)
    for key, value in stats.items():
        print(f"{key:>16}: {value}")

    if args.input is None:
        for value in ["roma", "torino", "bergamo", "parigi"]:
            print(f"posting list di {value!r}: {posting_list(index_dir, value)}")
    elif not args.simpletext:
        save_metrics(stats, args.input, args.limit)
        print(f"\nMetriche aggiunte a {METRICS_CSV}")
    if args.simpletext:
        print(f"\nApri i file .pst in {index_dir}/ per vedere le posting list in chiaro.")


if __name__ == "__main__":
    main()
