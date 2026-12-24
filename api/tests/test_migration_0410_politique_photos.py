"""La migration 0410 dit, dans le texte servi, les photos des sous-sols (#3856).

Jouée sur la politique d'AVANT, sous ses deux formes — le gabarit, et celle de l'éditeur
d'Admin › Pages légales (`&nbsp;`), que la production sert — : le texte d'après porte la
phrase acceptée, une seconde passe n'écrit rien, le retour arrière rend le texte d'avant ;
un texte réécrit à la main ne change pas.
"""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_photos import PHOTOS_SOUS_SOLS
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

M = charger_migration("0410")
CLE = "politique_confidentialite"

#: Le texte accepté par Philippe le 24/12/2026 (ticket #3856) : le changer est sa décision.
ACCEPTE = (
    "Photos des sous-sols : le conseil syndical peut déposer des photos des sous-sols et de "
    "leurs places sur le plan des lots. Seuls le conseil syndical et l'administration les "
    "voient. Elles sont prises en évitant les plaques d'immatriculation et les personnes, mais "
    "ne sont pas floutées. Elles sont conservées jusqu'à leur retrait par le conseil syndical, "
    "qui supprime le fichier. Vous pouvez demander le retrait d'une photo où figure votre "
    "véhicule ou votre personne en écrivant à l'adresse indiquée au point 1."
)


def _editeur(texte: str) -> str:
    return texte.replace("<li>", "<li><p>").replace("</li>", "</p></li>").replace("\xa0", "&nbsp;")


def _servie(texte: str):
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add(ConfigSite(cle=CLE, valeur=texte))
        s.commit()
    return moteur


def _lire(moteur) -> str:
    with Session(moteur) as s:
        return s.get(ConfigSite, CLE).valeur


def test_la_phrase_est_celle_acceptee():
    assert re.sub(r"<[^>]+>", "", PHOTOS_SOUS_SOLS).replace("\xa0", " ") == ACCEPTE


@pytest.mark.parametrize("forme", [str, _editeur], ids=["gabarit", "editeur"])
def test_la_phrase_se_pose_une_fois_et_se_defait(forme):
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(forme(PHOTOS_SOUS_SOLS), "")
    assert avant != apres
    moteur = _servie(avant)
    jouer_pas(moteur, M.upgrade)
    assert _lire(moteur) == apres
    jouer_pas(moteur, M.upgrade)
    assert _lire(moteur) == apres, "rejouée, elle écrit deux fois"
    jouer_pas(moteur, M.downgrade)
    assert _lire(moteur) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = _servie("<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, M.upgrade)
    assert _lire(moteur) == "<p>Texte de la copropriété.</p>"
