"""Le sous-titre de la connexion et du manuel PDF : le défaut se traduit, le réécrit non (#3354).

Constaté au post-check de la v3.147.0 : la couverture du PDF anglais disait « Votre espace
numérique de résidence » — le texte du PRODUIT, que le seed pose, et que personne n'avait
réécrit. La règle vit dans `utils/sous_titre_connexion` ; ce fichier tient ses deux rendus.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

from app.models.core import RoleUtilisateur
from app.seed import CONFIG_SITE_PAR_DEFAUT
from app.utils import sous_titre_connexion as st
from app.utils.manuel_pdf_pages import garde
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3444)

_AUTH_EN = Path(__file__).resolve().parents[2] / "front/src/lib/i18n/en/auth.ts"


def test_le_seed_pose_le_defaut_de_la_regle():
    assert CONFIG_SITE_PAR_DEFAUT[st.CLE] == st.DEFAUT


@pytest.mark.parametrize("valeur", [st.DEFAUT, f"  {st.DEFAUT} ", None])
def test_le_defaut_se_dit_dans_la_langue_du_lecteur(valeur):
    assert st.affiche(valeur, "fr") == (st.DEFAUT, "fr")
    texte, langue = st.affiche(valeur, "en")
    assert langue == "en" and texte != st.DEFAUT, "le défaut du produit reste en français"
    assert not st.reecrit(valeur)


@pytest.mark.parametrize("valeur", ["Notre résidence", ""])
def test_un_sous_titre_reecrit_reste_dans_sa_langue(valeur):
    assert st.affiche(valeur, "en") == (valeur, "fr")
    assert st.reecrit(valeur)


def test_l_ecran_et_le_pdf_traduisent_le_defaut_pareil():
    """Deux catalogues portent la traduction du défaut : celui du front (l'écran, qui la lit
    par `$t`) et celui de l'API (le PDF). Ils ne divergent pas."""
    lu = re.search(rf"'{re.escape(st.DEFAUT)}':\s*'([^']+)'", _AUTH_EN.read_text("utf-8"))
    assert lu, f"INCONNU : « {st.DEFAUT} » introuvable dans {_AUTH_EN.name}"
    assert st.affiche(st.DEFAUT, "en")[0] == lu[1]


def test_get_config_publie_le_fait_et_jamais_un_texte_traduit():
    with base_http() as moteur:
        public = client_http(moteur, None)[0]
        assert public.get("/config").json()[st.CLE_PUBLIQUE] == "0"
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        assert admin.put("/config", json={st.CLE: "Notre résidence"}).status_code == 200
        servi = public.get("/config", headers={"Accept-Language": "en"}).json()
        assert servi[st.CLE_PUBLIQUE] == "1"
        assert servi[st.CLE] == "Notre résidence"


def _garde(sous_titre: str, langue: str) -> str:
    return garde(
        "Les Tilleuls", "https://exemple.test", date(2026, 12, 11), None, sous_titre, langue
    )


def test_la_garde_du_pdf_anglais_traduit_le_defaut():
    html = _garde(st.DEFAUT, "en")
    assert st.DEFAUT not in html, "la couverture anglaise dit le défaut en français"
    assert f"{st.affiche(st.DEFAUT, 'en')[0]}<br>" in html


def test_la_garde_du_pdf_anglais_dit_la_langue_du_reecrit():
    assert '<span lang="fr">Notre résidence</span>' in _garde("Notre résidence", "en")
    assert 'lang="fr"' not in _garde("Notre résidence", "fr"), "le français n'a rien à déclarer"
