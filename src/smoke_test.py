"""Verifica che PyLucene funzioni: indicizza 2 colonne e legge una posting list.

Uso (dalla radice del repo, dentro il container):  python -m src.smoke_test
Output atteso: la versione di Lucene e le colonne t1#0 e t2#1.
"""
import shutil

from src import lucene_env

lucene_env.init()

from java.nio.file import Paths
from org.apache.lucene.document import Document, Field, StringField
from org.apache.lucene.index import DirectoryReader, IndexWriter, IndexWriterConfig, MultiTerms
from org.apache.lucene.search import DocIdSetIterator
from org.apache.lucene.store import FSDirectory
from org.apache.lucene.util import BytesRef

INDEX_DIR = "idx_smoke"


def main():
    print("Lucene", lucene_env.version())
    shutil.rmtree(INDEX_DIR, ignore_errors=True)

    directory = FSDirectory.open(Paths.get(INDEX_DIR))
    writer = IndexWriter(directory, IndexWriterConfig())
    columns = {"t1#0": ["roma", "milano"], "t2#1": ["roma", "napoli"]}
    for col_id, values in columns.items():
        doc = Document()  # 1 documento Lucene = 1 colonna
        doc.add(StringField("col_id", col_id, Field.Store.YES))
        for v in values:  # 1 termine esatto per valore distinto (slide pag. 14-16)
            doc.add(StringField("val", v, Field.Store.NO))
        writer.addDocument(doc)
    writer.commit()
    writer.close()

    reader = DirectoryReader.open(directory)
    postings = MultiTerms.getTermPostingsEnum(reader, "val", BytesRef("roma"))
    stored = reader.storedFields()
    found = []
    doc_id = postings.nextDoc()
    while doc_id != DocIdSetIterator.NO_MORE_DOCS:
        found.append(stored.document(doc_id).get("col_id"))
        doc_id = postings.nextDoc()
    reader.close()

    print("Posting list di 'roma':", found)
    assert sorted(found) == ["t1#0", "t2#1"], "Smoke test FALLITO"
    print("Smoke test OK")


if __name__ == "__main__":
    main()
