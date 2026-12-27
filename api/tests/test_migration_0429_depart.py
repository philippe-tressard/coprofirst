"""Les migrations du départ (#4132) : 0428 pose la table, 0429 la phrase dans le texte servi."""

from __future__ import annotations

import pytest
import sqlalchemy as sa

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_depart import DEPART_DE_LA_RESIDENCE, PASSAGES_DEPART
from tests.aides_base import moteur_de_test
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
APRES = DEFAULT_LEGAL[CLE]
((_avant, _servi),) = PASSAGES_DEPART
assert APRES.count(_servi) == 1
AVANT = APRES.replace(_servi, _avant)


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur])
def test_la_phrase_entre_une_fois_et_repart(forme):
    migration = charger_migration("0429")
    moteur = base_au_texte(CLE, forme(AVANT))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == forme(APRES)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(AVANT)


def test_un_passage_reecrit_par_la_copropriete_reste_le_sien():
    reecrit = AVANT.replace("Arrivée déclarée à l'inscription", "Arrivée")
    moteur = base_au_texte(CLE, reecrit)
    jouer_pas(moteur, charger_migration("0429").upgrade)
    assert texte_en_base(moteur, CLE) == reecrit and DEPART_DE_LA_RESIDENCE not in reecrit


def test_la_table_se_pose_se_retire_et_se_rejoue():
    migration, moteur = charger_migration("0428"), moteur_de_test()

    def colonnes():
        vue = sa.inspect(moteur)
        if "depart_compte" not in vue.get_table_names():
            return None
        return {
            (c["name"], str(c["type"]), c["nullable"]) for c in vue.get_columns("depart_compte")
        }

    du_modele = colonnes()
    jouer_pas(moteur, migration.downgrade)
    assert colonnes() is None
    for _ in range(2):
        jouer_pas(moteur, migration.upgrade)
        assert colonnes() == du_modele
