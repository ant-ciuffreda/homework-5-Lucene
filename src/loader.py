"""[Persona A - Dati] Lettura delle tabelle e normalizzazione dei valori.

CONTRATTO (non cambiarlo senza avvisare il gruppo):
    iter_columns(path, limit=None) -> iteratore di Column

FORMATO DEL DATASET (verificato su un campione reale)
-----------------------------------------------------
- `tables.tar.gz` (990 MB) contiene UN SOLO file `tables.json` (15,3 GB, ~550.000 tabelle).
- È in formato JSON Lines: UNA TABELLA PER RIGA, ogni riga è un oggetto JSON completo.
  -> si legge riga per riga con json.loads(), mai tutto il file in memoria.
- Si può leggere direttamente dal .tar.gz senza estrarlo (streaming):
      with tarfile.open(path, "r|gz") as tar:
          for member in tar:
              f = tar.extractfile(member)
              for line in f: table = json.loads(line)
  e anche da un file .jsonl normale (il campione di sviluppo, vedi README).

Campi usati di ogni tabella:
    _id["$oid"]          id univoco della tabella (extended JSON di MongoDB) -> table_id
    referenceContext     pagina Wikipedia di origine (utile nella demo)
    maxDimensions        {"row": r, "column": c} = INDICI massimi (partono da 0): righe = r + 1
    keyColumn            colonna chiave secondo l'euristica T2K (spunto per statistiche)
    cells                lista di celle, ognuna con:
        Coordinates      {"row": i, "column": j}
        isHeader         true/false
        type             "HEADER", "TEXT", "WIKILINK", "EMPTY" (verificare se ne esistono altri)
        cleanedText      testo pulito della cella  <- USARE QUESTO
        innerHTML        HTML grezzo               <- NON usare: valori uguali avrebbero HTML diverso

TRAPPOLE OSSERVATE NEL CAMPIONE
    1. Le colonne non sono pronte: vanno costruite raggruppando le celle per Coordinates.column.
    2. Le intestazioni non sono solo nella riga 0: possono esserci celle isHeader=true anche
       in altre righe (es. la prima colonna di più righe). Escluderle SEMPRE dai valori;
       come nome della colonna usare la prima cella header dall'alto, se c'è.
    3. `headersCleaned` è in ORDINE ALFABETICO e in parte in minuscolo: NON corrisponde
       all'ordine delle colonne. Non usarlo per i nomi.
    4. Celle mancanti: alcune righe hanno meno celle (celle unite). Raggruppare per coordinate
       funziona comunque; non assumere che ogni colonna abbia tutte le righe.
    5. Celle vuote: type "EMPTY" con cleanedText "". Nel campione compare anche "—" come
       segnaposto di cella vuota.
    6. Valori ripetuti nella stessa colonna (es. "singular" x 5): conta il valore DISTINTO.
"""
from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass(frozen=True)
class Column:
    table_id: str        # _id["$oid"] della tabella
    col_idx: int         # Coordinates.column
    col_name: str        # testo della prima cella header della colonna ("" se assente)
    values: frozenset    # valori DISTINTI già normalizzati, senza nulli e senza header

    @property
    def col_id(self) -> str:
        return f"{self.table_id}#{self.col_idx}"


def normalize_value(raw) -> Optional[str]:
    """Restituisce il valore normalizzato, oppure None se va scartato.

    TODO: applicare le regole della sezione "Decisioni" del README
    (minuscole, strip, NFKC, valori nulli incluso "—", valori numerici).
    """
    raise NotImplementedError


def iter_columns(path: str, limit: Optional[int] = None) -> Iterator[Column]:
    """Legge le tabelle da `path` (.tar.gz o .jsonl) e restituisce una Column per colonna.

    limit: legge solo le prime `limit` tabelle (per sviluppo e test veloci).
    TODO: implementare seguendo il formato e le trappole descritti in cima al file.
    """
    raise NotImplementedError
