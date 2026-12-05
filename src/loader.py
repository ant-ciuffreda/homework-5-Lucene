"""[Persona A - Dati] Lettura delle tabelle e normalizzazione dei valori.

CONTRATTO (non cambiarlo senza avvisare il gruppo):
    iter_columns(path) -> iteratore di Column
"""
from dataclasses import dataclass
from typing import Iterator, Optional


@dataclass(frozen=True)
class Column:
    table_id: str        # identificativo della tabella (es. nome file)
    col_idx: int         # posizione della colonna nella tabella
    col_name: str        # intestazione (può essere vuota)
    values: frozenset    # valori DISTINTI già normalizzati, senza nulli

    @property
    def col_id(self) -> str:
        return f"{self.table_id}#{self.col_idx}"


def normalize_value(raw) -> Optional[str]:
    """Restituisce il valore normalizzato, oppure None se va scartato.

    TODO: decisioni da fissare nel README (sezione "Decisioni"):
      - minuscole? strip degli spazi? normalizzazione Unicode (NFKC)?
      - quali stringhe contano come nulle ("", "null", "nan", "-", "n/a" ...)?
      - i valori numerici si scartano (come nel paper JOSIE) o si tengono?
    """
    raise NotImplementedError


def iter_columns(path: str) -> Iterator[Column]:
    """Legge tutte le tabelle sotto `path` e restituisce una Column per colonna.

    TODO: dipende dal formato del dataset Mentor "tables" (da ispezionare).
    """
    raise NotImplementedError
