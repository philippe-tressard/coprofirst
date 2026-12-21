"""La migration 0389 porte au texte servi les traitements réels (#3802 #3804 #3806).

Joue la migration sur la politique d'AVANT, sous ses deux formes — le gabarit, et celle de
l'éditeur d'Admin › Pages légales (`&nbsp;`, `<li><p>`) — : le texte d'après est celui
du gabarit, une seconde passe n'écrit rien, et le retour arrière rend le texte d'avant. Le
passage propre à l'instance de référence (Cloudflare) est joué dans le même texte, et
l'entrée des dossiers y est, comme là où la conservation est cochée (`conservation_politique`).
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.reglages import ConfigSite
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_conservation import AVANT_CONSERVATION, CONSERVATION_AFFAIRES
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

M = charger_migration("0389")
#: Une phrase écrite à la main par la référence, autour du passage Cloudflare.
REFERENCE = "<p>Cette société traite les adresses IP des visiteurs et {} .</p>"


def _avant(apres: str) -> str:
    """Le texte d'avant le lot, rendu depuis celui d'après."""
    for ancre, ajout in M.INSERTIONS:
        apres = apres.replace(
            M._selon(apres, ancre) + M._selon(apres, ajout), M._selon(apres, ancre)
        )
    for avant, nouveau in M.REMPLACEMENTS:
        apres = apres.replace(M._selon(apres, nouveau), M._selon(apres, avant))
    return apres


def _forme_editeur(texte: str) -> str:
    """Le texte tel que l'éditeur le réécrit : chaque puce en paragraphe, `&nbsp;`."""
    return texte.replace("<li>", "<li><p>").replace("</li>", "</p></li>").replace("\xa0", "&nbsp;")


def _gabarit() -> str:
    texte = DEFAULT_LEGAL["politique_confidentialite"] + REFERENCE.format(M.CLOUDFLARE_NOUVEAU)
    return texte.replace(AVANT_CONSERVATION, CONSERVATION_AFFAIRES + AVANT_CONSERVATION)


def _lire(moteur) -> str:
    with Session(moteur) as s:
        return s.get(ConfigSite, "politique_confidentialite").valeur


@pytest.mark.parametrize("forme", [str, _forme_editeur], ids=["gabarit", "editeur"])
def test_la_migration_pose_les_passages_une_fois_et_se_defait(forme):
    apres = forme(_gabarit())
    avant = _avant(apres)
    assert avant != apres
    for _, ajout in M.INSERTIONS:
        assert M._selon(apres, ajout) not in avant, "le texte d'avant porte déjà l'ajout"
    for ancien, nouveau in M.REMPLACEMENTS:
        assert M._selon(avant, ancien) in avant, f"passage sans prise : {ancien[:60]}"
        assert M._selon(apres, nouveau) not in avant, f"déjà servi : {nouveau[:60]}"
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add(ConfigSite(cle="politique_confidentialite", valeur=avant))
        s.commit()
    jouer_pas(moteur, M.upgrade)
    assert _lire(moteur) == apres
    jouer_pas(moteur, M.upgrade)
    assert _lire(moteur) == apres, "rejouée, elle écrit deux fois"
    jouer_pas(moteur, M.downgrade)
    assert _lire(moteur) == avant
