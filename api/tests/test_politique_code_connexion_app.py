"""La politique dit combien de temps le site garde le code qui connecte l'app (#4108).

Le texte se sert mot pour mot, et ce qu'il promet est ce que le code fait.
La migration : `test_politique_purges_migrations`.
"""

from __future__ import annotations

import re
from datetime import timedelta


from app.auth.remise_app import DUREE
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP, JETONS_RAFRAICHISSEMENT
from app.utils.purges_quotidiennes import FAMILLES_DU_JOUR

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
