"""[Persona C] Test di correttezza sul dataset costruito a mano (data/test/).

Idea:
  - data/test/ contiene poche tabelle progettate per coprire i casi difficili:
    pareggi, valori ripetuti nella stessa colonna, nulli, maiuscole/minuscole,
    colonne senza overlap, la tabella query stessa (deve essere esclusa).
  - data/test/expected.json contiene, per ogni query, la top-k calcolata A MANO.
  - Il test verifica: MergeList == atteso  e  MergeList == brute_force.
"""
import pytest


@pytest.mark.skip(reason="da implementare quando loader/indexer/mergelist sono pronti")
def test_mergelist_matches_expected():
    ...


@pytest.mark.skip(reason="da implementare quando loader/indexer/mergelist sono pronti")
def test_mergelist_matches_bruteforce():
    ...
