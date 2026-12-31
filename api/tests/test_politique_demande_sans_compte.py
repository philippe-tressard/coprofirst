"""La politique dit ce qu'une demande de badge garde d'une personne sans compte (#4370).

Les deux phrases sont celles que Philippe a acceptées le 30/12/2026 : elles se servent telles
quelles, et leur durée est celle que la purge applique.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_badges import (
    CONSERVATION_DEMANDES_DE_BADGE,
    DEMANDES_DE_BADGE,
    PASSAGES_SANS_COMPTE,
)
from app.utils.demandes_acces.conservation import CONSERVATION_TEXTES_JOURS
from app.utils.textes_livres import selon_forme_servie
from tests.aides_politique import texte_lu

CLE = "politique_confidentialite"

#: Les changer est la décision de Philippe (ticket #4370).
PHRASES = (
    "Le conseil syndical peut aussi enregistrer une demande pour une personne sans compte : son nom "
    "y est alors noté, et elle ne reçoit aucun message du site.",
    "La demande d'une personne sans compte est supprimée un an après sa fin ou, si elle reste "
    "ouverte, un an après le dernier geste fait sur elle.",
)


@pytest.mark.parametrize("phrase", PHRASES)
def test_la_phrase_acceptee_est_servie_une_fois(phrase):
    assert texte_lu(DEFAULT_LEGAL[CLE]).count(phrase) == 1


def test_un_an_est_la_duree_que_la_purge_applique():
    assert CONSERVATION_TEXTES_JOURS == 365


def test_la_migration_part_du_texte_que_la_0455_a_pose():
    """Chaque ancre s'y trouve une fois, sous la forme du gabarit et sous celle de l'éditeur."""
    pose = DEMANDES_DE_BADGE + CONSERVATION_DEMANDES_DE_BADGE
    edite = pose.replace("\xa0", "&nbsp;")
    for avant, apres in PASSAGES_SANS_COMPTE:
        assert (pose.count(avant), DEFAULT_LEGAL[CLE].count(apres)) == (1, 1)
        assert edite.count(selon_forme_servie(edite, avant)) == 1
