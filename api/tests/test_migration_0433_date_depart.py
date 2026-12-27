"""La migration 0433 insère la date du départ dans « Journal de sécurité » (#4132).

Se retire après la MEP.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_depart import DATE_AU_JOURNAL, JAMAIS_SON_ADRESSE
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
APRES = DEFAULT_LEGAL[CLE]
assert APRES.count(JAMAIS_SON_ADRESSE + DATE_AU_JOURNAL) == APRES.count(JAMAIS_SON_ADRESSE) == 1
AVANT = APRES.replace(DATE_AU_JOURNAL, "")


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_la_phrase_entre_une_fois_et_repart(forme):
    migration, moteur = charger_migration("0433"), base_au_texte(CLE, forme(AVANT))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == forme(APRES)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(AVANT)


def test_un_passage_reecrit_par_la_copropriete_reste_le_sien():
    reecrit = AVANT.replace(JAMAIS_SON_ADRESSE, "sans son adresse.")
    moteur = base_au_texte(CLE, reecrit)
    jouer_pas(moteur, charger_migration("0433").upgrade)
    assert texte_en_base(moteur, CLE) == reecrit
