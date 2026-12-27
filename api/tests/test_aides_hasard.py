"""La marque unique des données d'essai ne peut contenir aucun numéro (#4206)."""

from __future__ import annotations

import re

from tests.aides_hasard import marque_unique


def test_une_marque_ne_porte_ni_chiffre_ni_voyelle_et_reste_unique():
    marques = [marque_unique(8) for _ in range(2000)]
    assert all(re.fullmatch(r"[bcdfghjklmnpqrst]{8}", m) for m in marques)
    assert len(set(marques)) == len(marques), "deux comptes d'essai auraient la même adresse"
