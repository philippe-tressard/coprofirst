"""Les rôles, les statuts et le reporting se servent dans la langue du lecteur (#3392).

Le tableau de bord (`GET /telemetry/dashboard`) et la signature d'une réponse de la
Communauté rendaient leurs libellés en français à un lecteur anglais : « Conseil
syndical » à côté de « Tenant », « Tous les comptes » au-dessus de « Owner ». En
français, rien ne change.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.communaute import Idee, ReponseCommunaute
from app.models.core import RoleUtilisateur
from app.utils.messages_api import texte
from app.utils.roles_libelles import LIBELLES_ROLE, LIBELLES_STATUT
from tests.aides_base import compte, poser
from tests.aides_http import base_http, client_http


@pytest.fixture()
def moteur():
    with base_http() as m:
        yield m


def _libelles(lignes: list[dict]) -> set[str]:
    return {ligne["libelle"] for ligne in lignes}


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_qui_vient_se_lit_dans_la_langue_du_lecteur(moteur, langue):
    http, _ = client_http(moteur, RoleUtilisateur.admin, langue=langue)
    d = http.get("/telemetry/dashboard", params={"scope": "mois"}).json()
    adoption = d["adoption"]
    roles = {texte(v, langue) for v in LIBELLES_ROLE.values()}
    statuts = {texte(v, langue) for v in LIBELLES_STATUT.values()}
    assert _libelles(adoption["par_profil"]) and _libelles(adoption["par_profil"]) <= roles
    assert _libelles(adoption["par_type"]) <= statuts
    attendu = {
        "fr": ("Tous les comptes", "30 derniers jours"),
        "en": ("All accounts", "last 30 days"),
    }
    assert (adoption["global"]["libelle"], adoption["periode"]) == attendu[langue]
    assert {d["type"] for d in d["retour"]["liste_dormants"]} <= statuts
    assert d["retour"]["arrivants"]["periode"] == attendu[langue][1]


def test_les_libelles_anglais_des_roles_et_statuts_sont_distincts():
    """`_par` groupe par libellé, et l'écran le prend pour clé : deux rôles qui se
    diraient pareil en anglais fondraient deux lignes en une."""
    for table in (LIBELLES_ROLE, LIBELLES_STATUT):
        anglais = [texte(v, "en") for v in table.values()]
        assert len(set(anglais)) == len(anglais), anglais


@pytest.mark.parametrize(
    "langue, conseil, admin",
    [
        ("fr", "Conseil syndical", "Administrateur"),
        ("en", "Co-owners' council", "Administrator"),
    ],
)
def test_la_signature_d_une_reponse_se_lit_dans_la_langue_du_lecteur(
    moteur, langue, conseil, admin
):
    with Session(moteur) as s:
        cs = compte(s, prefixe="cs", roles_json=RoleUtilisateur.conseil_syndical.value).id
        adm = compte(s, prefixe="adm", roles_json=RoleUtilisateur.admin.value).id
    (idee,) = poser(moteur, Idee(titre="Bancs", description="…"))
    for auteur in (cs, adm):
        poser(
            moteur,
            ReponseCommunaute(rubrique="idee", cible_id=idee, contenu="Oui", auteur_id=auteur),
        )
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)
    roles = {r["auteur_id"]: r["auteur_role"] for r in http.get(f"/idees/{idee}/reponses").json()}
    assert roles == {cs: conseil, adm: admin}
