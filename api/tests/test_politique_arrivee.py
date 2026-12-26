"""La politique dit l'arrivée déclarée, mot pour mot dans les deux langues (#4130)."""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from tests import aides_textes_arrivee as acceptes
from tests.aides_politique import puces_lues

CLE = "politique_confidentialite"
POLITIQUES = {"fr": DEFAULT_LEGAL[CLE], "en": DEFAULT_LEGAL_EN[CLE]}


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_la_politique_sert_les_textes_acceptes(langue):
    puces = puces_lues(POLITIQUES[langue])
    for accepte in (acceptes.COLLECTE, acceptes.CONSERVATION):
        assert puces.count(accepte[langue]) == 1
