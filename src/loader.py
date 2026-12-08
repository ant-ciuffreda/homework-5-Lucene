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
import gzip
import json
import re
import tarfile
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import IO, Iterator, Optional

# --- Decisioni (sezione "Decisioni" del README; da confermare in riunione) -----------------
# Valori considerati nulli DOPO la normalizzazione (minuscole + strip + NFKC).
NULL_VALUES = frozenset({"", "\u2014", "\u2013", "-", "--", "null", "none", "nan", "n/a",
                         "unknown", "tbd", "tba"})
# Valori numerici scartati, come in JOSIE: interi e decimali con segno opzionale,
# separatori delle migliaia ("1,234" / "1.234" / "1 234"), percentuale finale.
# NON sono considerati numerici: date ("12/05/1990"), punteggi ("3-1"), valute ("$5"),
# unità ("5 km"). Restano valori testuali.
DROP_NUMERIC = True
_NUMERIC_RE = re.compile(r"^[+\-\u2212]?(\d+|\d{1,3}([,. ]\d{3})+)([.,]\d+)?%?$")
_SPACES_RE = re.compile(r"\s+")
# Dimensioni delle icone di Wikipedia rimaste nel testo (bandiere): "23x15px France", "20px".
# Senza toglierle "23x15px switzerland" e "switzerland" sarebbero valori diversi (join persi).
_ICON_RE = re.compile(r"\b\d+(?:x\d+)?px\b")


@dataclass(frozen=True)
class Column:
    table_id: str        # _id["$oid"] della tabella
    col_idx: int         # Coordinates.column
    col_name: str        # testo della prima cella header della colonna ("" se assente)
    values: frozenset    # valori DISTINTI già normalizzati, senza nulli e senza header

    @property
    def col_id(self) -> str:
        return f"{self.table_id}#{self.col_idx}"


def is_numeric(value: str) -> bool:
    """True se `value` (già normalizzato) è un numero secondo _NUMERIC_RE."""
    return bool(_NUMERIC_RE.match(value))


def normalize_value(raw) -> Optional[str]:
    """Restituisce il valore normalizzato, oppure None se va scartato.

    Passi: NFKC -> minuscole -> via le dimensioni delle icone ("23x15px") -> spazi interni
    compattati in uno solo -> strip.
    Scartati: None, valori senza lettere né cifre, valori nulli (NULL_VALUES),
    valori numerici (se DROP_NUMERIC).
    L'ordine conta: NFKC prima di tutto, così "\u00a0" (spazio non separabile) e le cifre
    a larghezza piena diventano caratteri normali prima dei controlli.
    """
    if raw is None:
        return None
    value = unicodedata.normalize("NFKC", str(raw))
    value = _ICON_RE.sub(" ", value.lower())
    value = _SPACES_RE.sub(" ", value).strip()
    # Senza nemmeno una lettera o una cifra il valore non porta informazione ("●", "?", "—").
    if not any(ch.isalnum() for ch in value):
        return None
    if value in NULL_VALUES:
        return None
    if DROP_NUMERIC and is_numeric(value):
        return None
    return value


# --- Lettura delle tabelle ------------------------------------------------------------------

def _iter_lines(path: str) -> Iterator[bytes]:
    """Righe del file, in streaming: .tar.gz/.tgz (ogni file dell'archivio), .gz o testo."""
    if path.endswith((".tar.gz", ".tgz")):
        # "r|gz" = modalità stream: legge l'archivio in sequenza senza mai estrarlo su disco.
        with tarfile.open(path, "r|gz") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                f: IO[bytes] = tar.extractfile(member)
                yield from f
    elif path.endswith(".gz"):
        with gzip.open(path, "rb") as f:
            yield from f
    else:
        with open(path, "rb") as f:
            yield from f


def iter_tables(path: str, limit: Optional[int] = None) -> Iterator[dict]:
    """Tabelle grezze (dict JSON), una per riga del file. Utile anche per le statistiche.

    Le righe vuote vengono saltate; una riga JSON non valida solleva ValueError con il
    numero di riga, così l'errore si ritrova subito nel file.
    """
    if limit is not None and limit <= 0:
        return
    n = 0
    for lineno, line in enumerate(_iter_lines(path), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            table = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}: riga {lineno} non è JSON valido ({e})") from e
        yield table
        n += 1
        if limit is not None and n >= limit:
            return


def table_id_of(table: dict) -> str:
    """`_id` in extended JSON di MongoDB ({"$oid": "..."}) oppure stringa semplice."""
    tid = table.get("_id")
    if isinstance(tid, dict):
        tid = tid.get("$oid")
    if not tid:
        raise ValueError("tabella senza _id")
    return str(tid)


def _is_header(cell: dict) -> bool:
    return bool(cell.get("isHeader")) or cell.get("type") == "HEADER"


def table_to_columns(table: dict) -> list:
    """Ricostruisce le colonne di una tabella raggruppando le celle per Coordinates.column.

    - celle header (isHeader o type HEADER), in qualunque riga: escluse dai valori;
      il nome della colonna è il testo della header con riga minima (la prima dall'alto)
    - celle mancanti (celle unite): nessun problema, si raggruppa per coordinate
    - valori ripetuti: insieme di valori distinti
    Restituisce anche le colonne senza valori validi (values vuoto): servono alle
    statistiche sui nulli; l'indexer le scarta da solo.
    """
    tid = table_id_of(table)
    values = defaultdict(set)
    header = {}  # col_idx -> (row, testo)
    seen_cols = set()
    for cell in table.get("cells") or []:
        coords = cell.get("Coordinates") or {}
        col, row = coords.get("column"), coords.get("row")
        if col is None:
            continue
        col = int(col)
        seen_cols.add(col)
        text = cell.get("cleanedText")
        if _is_header(cell):
            r = int(row) if row is not None else 0
            if text and text.strip() and (col not in header or r < header[col][0]):
                header[col] = (r, text.strip())
            continue
        v = normalize_value(text)
        if v is not None:
            values[col].add(v)
    max_col = (table.get("maxDimensions") or {}).get("column")
    if max_col is not None:
        seen_cols.update(range(int(max_col) + 1))
    return [Column(table_id=tid, col_idx=c,
                   col_name=header.get(c, (0, ""))[1],
                   values=frozenset(values.get(c, ())))
            for c in sorted(seen_cols)]


def iter_columns(path: str, limit: Optional[int] = None) -> Iterator[Column]:
    """Legge le tabelle da `path` (.tar.gz, .jsonl o .json) e restituisce una Column per colonna.

    limit: legge solo le prime `limit` tabelle (per sviluppo e test veloci).
    """
    for table in iter_tables(path, limit):
        yield from table_to_columns(table)


if __name__ == "__main__":
    # python -m src.loader data/raw/tables_10k.jsonl [limit]
    import sys
    import time
    p = sys.argv[1]
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else None
    t0 = time.perf_counter()
    n_cols = n_empty = n_vals = 0
    tables = set()
    for c in iter_columns(p, lim):
        tables.add(c.table_id)
        n_cols += 1
        n_vals += len(c.values)
        n_empty += not c.values
    dt = time.perf_counter() - t0
    print(f"tabelle={len(tables)} colonne={n_cols} colonne_vuote={n_empty} "
          f"valori_distinti_tot={n_vals} tempo={dt:.1f}s")
