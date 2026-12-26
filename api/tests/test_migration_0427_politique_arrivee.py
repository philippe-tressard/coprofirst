"""La migration 0427 pose les phrases de l'arrivée dans le texte servi, et les retire (#4130)."""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_arrivee import (
    ARRIVEE_RECENTE,
    CONSERVATION_ARRIVEE,
    PASSAGES_ARRIVEE,
)
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
APRES = DEFAULT_LEGAL[CLE]
AVANT = APRES
for _avant, _servi in PASSAGES_ARRIVEE:
    assert AVANT.count(_servi) == 1
    AVANT = AVANT.replace(_servi, _avant)


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur])
def test_les_phrases_entrent_une_fois_et_repartent(forme):
    migration = charger_migration("0427")
    moteur = base_au_texte(CLE, forme(AVANT))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == forme(APRES)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(AVANT)


def test_un_passage_reecrit_par_la_copropriete_reste_le_sien():
    reecrit = AVANT.replace("Vente d'un lot\xa0: le nom", "Ventes\xa0: le nom")
    moteur = base_au_texte(CLE, reecrit)
    jouer_pas(moteur, charger_migration("0427").upgrade)
    texte = texte_en_base(moteur, CLE)
    assert "Ventes\xa0: le nom" in texte and CONSERVATION_ARRIVEE not in texte
    assert ARRIVEE_RECENTE in texte  # l'autre passage entre quand même
