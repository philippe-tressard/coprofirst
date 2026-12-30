"""La 0453 referme deux puces de la politique servie, et rien d'autre (#4371).

Relu sur le HTML exact : les totaux de `<p>` et de `</p>` sont égaux avant comme après.

Se retire une fois livrée (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from tests.aides_base import moteur_de_test
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)
from tests.aides_politique import texte_lu

CLE = "politique_confidentialite"

#: La politique telle que la production la sert (30/12/2026), autour de la jointure. Le milieu
#: de la seconde puce est coupé.
PREMIERE = (
    "<ul><li><p>Baux enregistrés par un bailleur, avec l'identité du locataire qu'il y a "
    "saisie&nbsp;: conservés tant que le compte du bailleur existe, et supprimés avec lui. À la "
    "fin du bail, l'adresse électronique et le téléphone saisis sont effacés&nbsp;; le nom et le "
    "prénom restent, pour l'historique du lot. Un bail que le conseil syndical enregistre pour un "
    "lot dont le copropriétaire n'a pas de compte est conservé jusqu'à ce que ce copropriétaire le "
    "reprenne en s'inscrivant, ou que le conseil le supprime."
)
SECONDE = (
    "Historique des baux et des lots loués&nbsp;: chaque geste est conservé avec son auteur et sa "
    "date.</p></li><li><p>Vente d'un lot&nbsp;: le nom.</p></li></ul>"
)
SERVI = PREMIERE + "</li><li>" + SECONDE
REPARE = PREMIERE + "</p></li><li><p>" + SECONDE

#: Des textes déjà bien formés : le gabarit, ce que l'éditeur en rend, et un texte dont les puces
#: n'ont pas de paragraphe mais dont les espaces insécables sont en entités.
BIEN_FORMES = {
    "gabarit": DEFAULT_LEGAL[CLE],
    "editeur": forme_de_l_editeur(DEFAULT_LEGAL[CLE]),
    "puces-nues-entites": DEFAULT_LEGAL[CLE].replace("\xa0", "&nbsp;"),
    "extrait-repare": REPARE,
    "reecrit": "<p>Notre politique.</p>",
}


def test_les_deux_puces_se_referment_sans_un_mot_de_change():
    migration = charger_migration("0453")
    moteur = base_au_texte(CLE, SERVI)
    for _ in range(2):  # un redémarrage la rejoue
        jouer_pas(moteur, migration.upgrade)
        assert texte_en_base(moteur, CLE) == REPARE
    assert texte_lu(REPARE) == texte_lu(SERVI)
    jouer_pas(moteur, migration.downgrade)
    assert texte_en_base(moteur, CLE) == SERVI


@pytest.mark.parametrize("texte", BIEN_FORMES.values(), ids=BIEN_FORMES)
def test_un_texte_bien_forme_ne_bouge_pas(texte):
    moteur = base_au_texte(CLE, texte)
    jouer_pas(moteur, charger_migration("0453").upgrade)
    assert texte_en_base(moteur, CLE) == texte


def test_sans_texte_en_base_rien_ne_s_ecrit():
    moteur = moteur_de_test()
    migration = charger_migration("0453")
    for pas in (migration.upgrade, migration.downgrade):
        jouer_pas(moteur, pas)
    with Session(moteur) as s:
        assert s.get(ConfigSite, CLE) is None
