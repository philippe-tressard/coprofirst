"""Les migrations 0428 et 0429 posent leurs puces dans le texte SERVI (#4108, #4112).

Sous les deux formes que la base porte : celle du gabarit et celle de l'éditeur. Ce fichier se
retire après la MEP.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP
from app.seed.contenus_legaux_durees import DUREES_ANNONCEES
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

pytestmark = pytest.mark.avec_base

CLE = "politique_confidentialite"
#: Le numéro s'écrit en toutes lettres : `test_migrations_livrees_sans_test` le lit.
POSES = [
    pytest.param(charger_migration("0428"), CODE_CONNEXION_APP, id="0428"),
    pytest.param(charger_migration("0429"), "".join(DUREES_ANNONCEES), id="0429"),
]


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
@pytest.mark.parametrize(("m", "puces"), POSES)
def test_les_puces_se_posent_une_fois_et_se_defont(m, puces, forme):
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(forme(puces), "")
    assert avant != apres
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == avant


@pytest.mark.parametrize(("m", "puces"), POSES)
def test_un_texte_reecrit_ne_change_pas(m, puces):
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, m.upgrade)
    assert puces not in (servi := texte_en_base(moteur, CLE))
    assert servi == "<p>Texte de la copropriété.</p>"
