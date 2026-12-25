"""La migration 0417 pose, dans la politique servie, la puce de Google et d'Apple (#3775).

Jouée sur la politique d'AVANT, sous la forme du gabarit et sous celle de l'éditeur : elle
pose la puce acceptée et compte sept fonctions, ne réécrit rien rejouée, se défait ; un texte
que l'administration a réécrit garde son compte. Se retire après la MEP.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL, FONCTIONS_TIERS
from app.seed.contenus_legaux_connexion_externe import CONNEXION_EXTERNE
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

M = charger_migration("0417")
CLE = "politique_confidentialite"


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_la_puce_se_pose_une_fois_et_se_defait(forme):
    apres = forme(DEFAULT_LEGAL[CLE])
    assert forme(CONNEXION_EXTERNE) in apres
    avant = apres.replace(forme(CONNEXION_EXTERNE), "").replace(
        FONCTIONS_TIERS, M.FONCTIONS_TIERS_SIX
    )
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, M.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, M.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_garde_son_compte():
    texte = f"<p>{M.FONCTIONS_TIERS_SIX} :</p><ul><li>Les nôtres.</li></ul>"
    moteur = base_au_texte(CLE, texte)
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, CLE) == texte
