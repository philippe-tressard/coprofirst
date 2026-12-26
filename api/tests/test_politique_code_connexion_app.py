"""La politique dit combien de temps le site garde le code qui connecte l'app (#4108).

Le texte se sert mot pour mot, et ce qu'il promet est ce que le code fait. La migration 0423 le
pose dans le texte SERVI, sous ses deux formes ; cette partie se retire après la MEP.
"""

from __future__ import annotations

import re
from datetime import timedelta

import pytest

from app.auth.remise_app import DUREE
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP, JETONS_RAFRAICHISSEMENT
from app.utils.purges_quotidiennes import FAMILLES_DU_JOUR
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"

#: Le texte soumis à Philippe (#4108) : le changer est sa décision.
SOUMIS = (
    "Code qui connecte l'application depuis le navigateur : il sert une seule fois, pendant une "
    "minute. Le site ne garde pas le code lui-même, seulement des empreintes et des dates "
    "rattachées à votre compte, pour reconnaître un code volé. Elles sont effacées au plus tard "
    "le lendemain, ou avec votre compte."
)


def test_la_puce_est_le_texte_soumis_sous_celle_des_jetons():
    assert re.sub(r"<[^>]+>", "", CODE_CONNEXION_APP).replace("\xa0", " ") == SOUMIS
    assert DEFAULT_LEGAL[CLE].count(JETONS_RAFRAICHISSEMENT + CODE_CONNEXION_APP) == 1


def test_le_texte_dit_ce_que_le_code_fait():
    assert DUREE == timedelta(minutes=1)
    assert "codes_app" in FAMILLES_DU_JOUR, "« au plus tard le lendemain » n'est plus tenu"


# ── La migration — se retire après la MEP ────────────────────────────────────


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_la_puce_se_pose_une_fois_et_se_defait(forme):
    m = charger_migration("0423")
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(forme(CODE_CONNEXION_APP), "")
    assert avant != apres
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, charger_migration("0423").upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Texte de la copropriété.</p>"
