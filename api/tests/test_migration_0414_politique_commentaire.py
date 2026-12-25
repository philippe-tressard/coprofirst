"""La migration 0414 dit, dans le texte servi, le commentaire laissé sur une location (#4055).

Jouée sur la politique d'AVANT, sous ses trois formes — le gabarit, celle de l'éditeur
d'Admin › Pages légales (`&nbsp;`), celle de la production — : le texte d'après porte la rédaction neuve, une seconde
passe n'écrit rien, le retour arrière rend le texte d'avant ; un texte réécrit ne change pas.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_HISTORIQUE_BAUX,
    CONSERVATION_HISTORIQUE_LOCATIONS,
)
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

M = charger_migration("0414")
CLE = "politique_confidentialite"


def _production(texte: str) -> str:
    """La puce telle que la production la sert le 25/12/2026 : `<li>…</p></li>`, le paragraphe
    fermé sans avoir été ouvert — la 0407 l'y a insérée dans un texte de l'éditeur."""
    return forme_de_l_editeur(texte).replace(
        "<li><p>Historique des baux", "<li>Historique des baux"
    )


@pytest.mark.parametrize(
    "forme", [str, forme_de_l_editeur, _production], ids=["gabarit", "editeur", "production"]
)
def test_la_puce_se_remplace_et_se_defait(forme):
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(
        forme(CONSERVATION_HISTORIQUE_LOCATIONS), forme(CONSERVATION_HISTORIQUE_BAUX)
    )
    assert avant != apres
    moteur = base_au_texte(CLE, avant)
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, CLE) == apres, "rejouée, elle écrit deux fois"
    jouer_pas(moteur, M.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Texte de la copropriété.</p>"
