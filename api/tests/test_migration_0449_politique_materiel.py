"""La 0449 pose les trois passages des clés et du matériel, puce par puce (#4362).

Relu sur le HTML exact, pas sur le texte lu : deux puces collées sortaient de l'habillage de
l'éditeur avec un paragraphe jamais fermé et un autre fermé sans être ouvert. Les totaux de
`<p>` et de `</p>` restaient égaux, et rien ne le voyait.

Se retire une fois livrée (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_materiel import PASSAGES_MATERIEL
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"

#: Trois puces de la politique, telles que la production les sert (30/12/2026).
SERVI = (
    "<ul><li><p><strong>Objets d'accès&nbsp;:</strong> badges Vigik et télécommandes de parking, "
    "avec leur porteur et le lot auquel ils sont rattachés.</p></li></ul>"
    "<ul><li><p>La gestion : les détenteurs de badges et de télécommandes.</p></li></ul>"
)


def _sans_le_lot() -> str:
    texte = DEFAULT_LEGAL[CLE]
    for avant, apres in PASSAGES_MATERIEL:
        assert texte.count(apres) == 1
        texte = texte.replace(apres, avant)
    return texte


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_aller_second_passage_et_retour(forme):
    d_avant, attendu = forme(_sans_le_lot()), forme(DEFAULT_LEGAL[CLE])
    assert d_avant != attendu
    migration = charger_migration("0449")
    moteur = base_au_texte(CLE, d_avant)
    for _ in range(2):  # un redémarrage la rejoue
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == attendu
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == d_avant


def test_sur_l_extrait_servi_chaque_puce_a_son_paragraphe():
    migration = charger_migration("0449")
    moteur = base_au_texte(CLE, SERVI)
    jouer_pas(moteur, migration.upgrade)
    pose = texte_en_base(moteur, CLE)
    assert (
        "le lot auquel ils sont rattachés.</p></li>"
        "<li><p><strong>Clés et matériel de la copropriété&nbsp;:</strong> le conseil"
    ) in pose
    assert "dans ces notifications ni dans les journaux.</p></li></ul>" in pose
    assert "de clés et de matériel de la copropriété.</p></li></ul>" in pose
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == SERVI
