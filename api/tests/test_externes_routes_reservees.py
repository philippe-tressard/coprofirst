"""Un compte EXTERNE — syndic, mandataire, aidant — n'ouvre aucune route réservée (#3549).

## Pourquoi

L'en-tête de `utils/visibility/__init__.py` disait « Syndic : lecture seule sur tout ».
Le balayage des routes GET l'a démenti : le syndic reçoit 403 sur la plupart des
lectures du conseil (`/prestataires/contrats`…). L'en-tête dit désormais où la règle se
lit : la dépendance de la route d'abord, et les statuts externes portent le rôle `externe`
(`utils/roles_du_statut.STATUTS_EXTERNES`), qu'aucune dépendance réservée n'admet.

## Ce que ce fichier tient

Chaque route GET montée qui prend une dépendance RÉSERVÉE — relevée sur ce que FastAPI lui
résout, jamais sur une liste — refuse un compte de chaque statut externe, aux rôles que
son statut lui confère (`roles_du_statut`) : 403, ou 422 quand une dépendance de la route
rejette la requête avant la réservation (`/acces/admin/{type_cle}/export.csv` lit son type
de clé d'abord). Ni l'un ni l'autre ne lit rien ; un 200 ou un 404 l'aurait passée.

## Ce qu'il ne fait pas

Il ne dit rien des routes ouvertes à tous les comptes : ce qu'un externe y lit dépend de
la visibilité de chaque objet, que tiennent les tests de `utils/visibility`. Et il ne
vérifie pas qu'un commentaire est juste : les renvois de l'en-tête, seulement qu'ils mènent
quelque part (`test_renvois_securite.py`).
"""

from __future__ import annotations

import pytest

from app.auth import deps
from app.main import app
from app.utils.roles_du_statut import STATUTS_EXTERNES, roles_du_statut
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401
from tests.aides_sources import chemin_concret, operations_montees, resout

#: Les dépendances qui réservent une route ; un compte externe n'en satisfait aucune.
RESERVEES = {
    deps.require_cs_or_admin,
    deps.require_admin,
    deps.require_operateur,
    deps.require_proprietaire,
}

#: Une requête refusée : par la réservation, ou rejetée avant elle (voir l'en-tête).
REFUS = {403, 422}


def _routes_reservees() -> list[str]:
    return sorted(
        {
            chemin
            for methode, chemin, route in operations_montees(app)
            if methode == "GET" and resout(route.dependant, RESERVEES)
        }
    )


def test_la_releve_voit_des_routes_reservees():
    #  Le cas zéro : une relève vide passerait le test ci-dessous sans rien vérifier.
    #  Le 14/12/2026, 110 routes GET prennent l'une de ces dépendances.
    assert len(_routes_reservees()) >= 100


@pytest.mark.parametrize("statut", sorted(STATUTS_EXTERNES, key=lambda s: s.value))
def test_un_externe_est_refuse_sur_chaque_route_reservee(moteur, statut):
    roles = roles_du_statut(statut)
    http, _ = client_http(
        moteur, roles[0], statut=statut, roles_json=",".join(r.value for r in roles)
    )
    ouvertes = {
        chemin: code
        for chemin in _routes_reservees()
        if (code := http.get(chemin_concret(chemin)).status_code) not in REFUS
    }
    assert not ouvertes, (
        f"Un compte {statut.value} ouvre des routes réservées — l'en-tête de "
        f"`utils/visibility` dit qu'aucune ne l'admet : {ouvertes}"
    )
