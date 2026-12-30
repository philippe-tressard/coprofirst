"""La 0455 pose les deux passages d'une demande de badge, puce par puce (#4370).

Relu sur le HTML exact, sous les deux formes : le gabarit, et celle de l'éditeur que la
production sert (`<li><p>…&nbsp;…</p></li>`), où deux puces collées sortaient mal fermées (#4371).

Se retire une fois livrée (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_badges import PASSAGES_DEMANDES
from app.seed.contenus_legaux_materiel import CLES_ET_MATERIEL, CONSERVATION_CLES_ET_MATERIEL
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
FORMES = pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])


def _sans_le_lot() -> str:
    texte = DEFAULT_LEGAL[CLE]
    for avant, apres in PASSAGES_DEMANDES:
        assert texte.count(apres) == 1
        texte = texte.replace(apres, avant)
    return texte


@FORMES
def test_aller_second_passage_et_retour(forme):
    d_avant, attendu = forme(_sans_le_lot()), forme(DEFAULT_LEGAL[CLE])
    assert d_avant != attendu
    migration = charger_migration("0455")
    moteur = base_au_texte(CLE, d_avant)
    for _ in range(2):  # un redémarrage la rejoue
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == attendu
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == d_avant


def test_sur_un_extrait_servi_chaque_puce_a_son_paragraphe():
    puces = CLES_ET_MATERIEL + "<li>Voisine.</li>", CONSERVATION_CLES_ET_MATERIEL
    servi = "".join(forme_de_l_editeur(f"<ul>{p}</ul>") for p in puces)
    moteur = base_au_texte(CLE, servi)
    migration = charger_migration("0455")
    jouer_pas(moteur, migration.upgrade)
    pose = texte_en_base(moteur, CLE)
    assert (
        "</p></li><li><p><strong>Demandes de badge ou de télécommande&nbsp;:</strong> le type"
    ) in pose
    assert "au syndic ni au bailleur.</p></li><li><p>Voisine.</p></li></ul>" in pose
    assert "</p></li><li><p>Demandes de badge ou de télécommande&nbsp;: les comm" in pose
    assert "de la personne qui l'a faite.</p></li></ul>" in pose
    #  Chaque puce s'ouvre et se ferme avec SON paragraphe : aucune jointure nue.
    assert "</li><li>" not in pose.replace("</p></li><li><p>", "")
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == servi


def test_une_politique_reecrite_ne_bouge_pas():
    moteur = base_au_texte(CLE, "<p>Notre politique.</p>")
    jouer_pas(moteur, charger_migration("0455").upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Notre politique.</p>"
