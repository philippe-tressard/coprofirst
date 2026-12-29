"""La 0444 passe la politique servie à la phrase de l'alerte d'un dossier urgent (#4325).

Se retire une fois livrée (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_notifications import ALERTE_DOSSIER
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
SERVIE = DEFAULT_LEGAL[CLE]
D_AVANT = SERVIE.replace(ALERTE_DOSSIER[0][1], ALERTE_DOSSIER[0][0])


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_aller_rejeu_et_retour(forme):
    assert D_AVANT != SERVIE
    migration = charger_migration("0444")
    moteur = base_au_texte(CLE, forme(D_AVANT))
    for _ in range(2):  # un redémarrage la rejoue
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == forme(SERVIE)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == forme(D_AVANT)


def test_un_texte_reecrit_a_la_main_ne_change_pas():
    a_la_main = D_AVANT.replace("part vers votre téléphone", "arrive sur votre téléphone")
    assert a_la_main != D_AVANT
    moteur = base_au_texte(CLE, a_la_main)
    jouer_pas(moteur, charger_migration("0444").upgrade)
    assert texte_en_base(moteur, CLE) == a_la_main
