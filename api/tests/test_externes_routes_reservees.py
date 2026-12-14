"""Une route réservée juge le DROIT avant la requête : 401 ou 403, jamais 422 (#3549, #3556).

## Pourquoi

L'en-tête de `utils/visibility/__init__.py` disait « Syndic : lecture seule sur tout ».
Le balayage des routes l'a démenti : le syndic reçoit 403 sur la plupart des lectures du
conseil. Les statuts externes portent le rôle `externe`
(`utils/roles_du_statut.STATUTS_EXTERNES`), qu'aucune dépendance réservée n'admet (#3549).

Le même balayage a trouvé quatre routes du parc d'accès (`routers/acces/parc.py`) qui
répondaient 422 à un compte sans droit : `type_acces_demande`, déclarée AVANT la
réservation dans leur signature, refusait le type de clé avant que FastAPI, qui résout les
dépendances dans l'ordre de déclaration, n'arrive à `require_cs_or_admin` (#3556). Le droit
se juge d'abord, par la dépendance centrale.

## Ce que ce fichier tient

Chaque opération montée — toutes méthodes — qui prend une dépendance RÉSERVÉE, relevée sur
ce que FastAPI lui résout et jamais sur une liste, répond :
- 403 à un compte de chaque statut externe, aux rôles que son statut lui confère ;
- 401 à un visiteur anonyme ;
avec des paramètres de chemin valides en forme (`1`) comme invalides (`x`), et un corps JSON
lisible mais vide. Un 422 dirait que la requête a été jugée avant le droit.

## Ce qu'il ne tient pas

- Un corps qui n'est pas du JSON : FastAPI le décode avant toute dépendance, et répond 422
  même à un anonyme, sur toute route à corps (#3556, mesuré, laissé à trancher).
- Les paramètres de requête et les corps multipart : non éprouvés.
- Les routes ouvertes à tous les comptes : ce qu'un externe y lit dépend de la visibilité de
  chaque objet, que tiennent les tests de `utils/visibility`.
"""

from __future__ import annotations

import re

import pytest

from app.auth import deps
from app.main import app
from app.models.core import RoleUtilisateur
from app.utils.roles_du_statut import STATUTS_EXTERNES, roles_du_statut
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401
from tests.aides_sources import operations_montees, resout

#: Les dépendances qui réservent une route ; un compte externe n'en satisfait aucune.
RESERVEES = {
    deps.require_cs_or_admin,
    deps.require_admin,
    deps.require_operateur,
    deps.require_proprietaire,
}

#: Les valeurs d'un paramètre de chemin : valide en forme, puis invalide pour tous.
VALEURS_DU_CHEMIN = ("1", "x")


def _operations_reservees() -> list[tuple[str, str]]:
    return sorted(
        {
            (methode, chemin)
            for methode, chemin, route in operations_montees(app)
            if resout(route.dependant, RESERVEES)
        }
    )


def _codes_inattendus(http, attendu: int) -> dict[str, int]:
    """Chaque opération réservée appelée par `http` ; rend celles qui ne répondent pas `attendu`."""
    ecarts = {}
    for methode, chemin in _operations_reservees():
        corps = {"json": {}} if methode in ("POST", "PUT", "PATCH") else {}
        for valeur in VALEURS_DU_CHEMIN:
            concret = re.sub(r"\{[^}]+\}", valeur, chemin)
            code = http.request(methode, concret, **corps).status_code
            if code != attendu:
                ecarts[f"{methode} {concret}"] = code
    return ecarts


def test_la_releve_voit_des_routes_reservees():
    #  Le cas zéro : une relève vide passerait les tests ci-dessous sans rien vérifier.
    #  Le 14/12/2026 : 289 opérations, dont 110 GET.
    operations = _operations_reservees()
    assert len(operations) >= 250
    assert sum(m == "GET" for m, _ in operations) >= 100


@pytest.mark.parametrize("statut", sorted(STATUTS_EXTERNES, key=lambda s: s.value))
def test_un_externe_est_refuse_avant_que_sa_requete_soit_jugee(moteur, statut):
    roles = roles_du_statut(statut)
    http, _ = client_http(
        moteur, roles[0], statut=statut, roles_json=",".join(r.value for r in roles)
    )
    ecarts = _codes_inattendus(http, 403)
    assert not ecarts, f"Un compte {statut.value} n'est pas refusé en 403 : {ecarts}"


def test_un_anonyme_est_refuse_avant_que_sa_requete_soit_jugee(moteur):
    http, _ = client_http(moteur, None)
    ecarts = _codes_inattendus(http, 401)
    assert not ecarts, f"Un anonyme n'est pas refusé en 401 : {ecarts}"


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_le_conseil_garde_les_codes_de_l_export(moteur, role):
    """Pour qui a le droit, rien ne change : le fichier d'un type connu, 422 pour un autre."""
    http, _ = client_http(moteur, role)
    assert http.get("/acces/admin/vigik/export.csv").status_code == 200
    inconnu = http.get("/acces/admin/x/export.csv")
    assert (inconnu.status_code, inconnu.json()["code"]) == (422, "type_invalide_types_acces")
