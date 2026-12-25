"""La migration 0412 dit, dans le texte servi, le commentaire laissé sur une location (#4055).

Jouée sur la politique d'AVANT, sous ses deux formes — le gabarit, et celle de l'éditeur
d'Admin › Pages légales (`&nbsp;`) — : le texte d'après porte la rédaction neuve, une seconde
passe n'écrit rien, le retour arrière rend le texte d'avant ; un texte réécrit ne change pas.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_HISTORIQUE_BAUX,
    CONSERVATION_HISTORIQUE_LOCATIONS,
)
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

M = charger_migration("0412")
CLE = "politique_confidentialite"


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


@pytest.mark.parametrize("forme", [str, _editeur], ids=["gabarit", "editeur"])
def test_la_puce_se_remplace_et_se_defait(forme):
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(
        forme(CONSERVATION_HISTORIQUE_LOCATIONS), forme(CONSERVATION_HISTORIQUE_BAUX)
    )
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
