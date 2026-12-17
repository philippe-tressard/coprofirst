"""La liste des comptes est servie CLASSÉE par nom de famille, puis prénom.

## Le constat (17/12/2026)

Signalé à l'écran : le choix « En main » de la saisie d'un badge proposait les
résidents dans le désordre. `GET /admin/utilisateurs` les servait du plus
récemment inscrit au plus ancien, et le formulaire (`BadgesCopropriete`) les
rend tels quels — comme Délégations et la correction d'un import de lots, qui
lisent la même liste.

Le classement est servi par la route (`noms.cle_de_classement`, la règle des
listes de personnes, #2505) plutôt que recopié dans chaque écran : l'app iOS
affiche l'ordre reçu.

## Ce que ce test tient

La VRAIE route, avec des comptes dont l'ordre d'inscription, l'ordre des prénoms
et l'ordre des noms diffèrent tous trois : un retour à l'ordre d'inscription, ou
un classement par prénom, échoue. Le jeu porte un accent en tête de nom, une
casse différente et deux homonymes départagés par le prénom.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from tests.aides_base import compte
from tests.aides_http import base_http, client_http

#: Dans l'ordre d'INSCRIPTION — ni celui des noms, ni celui des prénoms.
INSCRITS = [
    ("Alice", "Morel"),
    ("Zoé", "Élise"),
    ("Bruno", "durand"),
    ("Anne", "MOREL"),
    ("Claire", "Faure"),
]

#: Le nom d'abord, sans casse ni accent ; le prénom en départage.
ATTENDU = [
    ("Bruno", "durand"),
    ("Zoé", "Élise"),
    ("Claire", "Faure"),
    ("Alice", "Morel"),
    ("Anne", "MOREL"),
]


@pytest.mark.parametrize("role", [RoleUtilisateur.admin, RoleUtilisateur.conseil_syndical])
def test_la_liste_des_comptes_est_classee_par_nom(role):
    with base_http() as moteur:
        with Session(moteur) as session:
            for prenom, nom in INSCRITS:
                compte(session, prefixe="classe", prenom=prenom, nom=nom)
        http, _ = client_http(moteur, role)
        reponse = http.get("/admin/utilisateurs")
    assert reponse.status_code == 200, reponse.text
    vus = [(c["prenom"], c["nom"]) for c in reponse.json() if c["email"].startswith("classe-")]
    assert len(vus) == len(INSCRITS), "cas zéro : les comptes du jeu doivent être servis"
    assert vus == ATTENDU
