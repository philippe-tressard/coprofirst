"""Admin › Modèles e-mail › Historique des envois : retrouver un envoi (#4428).

L'écran montrait les dix derniers envois sur quatre-vingt-dix jours conservés : « cette
personne a-t-elle reçu son courriel ? » restait sans réponse.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.exploitation import HistoriqueEmail
from app.utils import horloge
from app.utils.historique_courriels import ENVOIS_TROUVES_MAX
from app.utils.recuperer import DERNIERS_RAPPORTS
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.usefixtures("heure_hostile")

_ROUTE = "/admin/emails/historique"


def _envois(moteur, n: int, **champs) -> None:
    valeurs = {"code": "ticket_cree", "destinataire": "a@exemple.test", "sujet": "Dossier créé"}
    with Session(moteur) as session:
        for i in range(n):
            session.add(
                HistoriqueEmail(
                    **{
                        **valeurs,
                        "cree_le": horloge.maintenant() - timedelta(minutes=i),
                        **champs,
                    }
                )
            )
        session.commit()


def _lire(http, **criteres) -> list[dict]:
    reponse = http.get(_ROUTE, params=criteres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def test_la_recherche_est_reservee_a_l_administration():
    with base_http() as moteur:
        assert client_http(moteur, None)[0].get(_ROUTE, params={"q": "a"}).status_code == 401
        conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert conseil.get(_ROUTE, params={"q": "a"}).status_code == 403


def test_sans_critere_les_derniers_avec_un_mot_tout_l_historique():
    with base_http() as moteur:
        _envois(moteur, 15)
        _envois(moteur, 1, destinataire="camille@exemple.test", cree_le=il_y_a_jours(60))
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        assert len(_lire(http)) == DERNIERS_RAPPORTS
        assert [e["destinataire"] for e in _lire(http, q="CAMILLE cree")] == [
            "camille@exemple.test"
        ]
        assert _lire(http, q="camille toiture") == []


def test_le_statut_se_filtre_seul_ou_avec_un_mot():
    with base_http() as moteur:
        _envois(moteur, 12)
        _envois(moteur, 1, statut="erreur", erreur="boîte pleine", destinataire="b@exemple.test")
        _envois(moteur, 1, statut="ignore")
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        assert [e["destinataire"] for e in _lire(http, statut="erreur")] == ["b@exemple.test"]
        assert len(_lire(http, statut="succes")) == 12
        assert _lire(http, statut="erreur", q="a@exemple.test") == []
        assert http.get(_ROUTE, params={"statut": "perdu"}).status_code == 422


def test_les_resultats_sont_plafonnes():
    with base_http() as moteur:
        _envois(moteur, ENVOIS_TROUVES_MAX + 5)
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        assert len(_lire(http, q="dossier")) == ENVOIS_TROUVES_MAX
        assert len(_lire(http, statut="succes")) == ENVOIS_TROUVES_MAX


def test_l_ecran_annonce_le_plafond_du_serveur():
    """Au plafond, l'écran dit que la liste est coupée : son nombre est celui d'ici."""
    ecran = (
        Path(__file__).resolve().parents[2]
        / "front/src/lib/components/HistoriqueEnvoisEmail.svelte"
    ).read_text(encoding="utf-8")
    assert re.findall(r"TROUVES_MAX = (\d+);", ecran) == [str(ENVOIS_TROUVES_MAX)]
