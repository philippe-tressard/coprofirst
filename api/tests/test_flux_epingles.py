"""Le compte du bandeau « Épinglé » : `GET /flux/epingles` (#2914).

Aucun test n'appelait cette route : le contrôle des routeurs nommés la croyait
couverte parce que « epingles.py » était la clé d'une table d'un AUTRE contrôle.
Elle sert l'avertissement de plafond affiché au moment d'épingler ; ce fichier
tient sa porte (le conseil syndical et l'administration) et ce qu'elle compte :
les actualités épinglées non archivées, et depuis #3653 les affaires épinglées non
closes, non archivées et non absorbées — celles que le bandeau montre.
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from app.utils.nature_affaire import ACTUALITE
from tests.aides_http import client_http
from tests.aides_suivi import affaire_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

URL = "/flux/epingles"


def test_un_anonyme_est_refuse(moteur):
    anonyme, _ = client_http(moteur, None)

    assert anonyme.get(URL).status_code == 401


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.propriétaire])
def test_un_habitant_ne_compte_pas_les_epingles(moteur, role):
    http, _ = client_http(moteur, role)

    assert http.get(URL).status_code == 403


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_sans_epingle_le_compte_est_nul(moteur, role):
    http, _ = client_http(moteur, role)

    r = http.get(URL)

    assert r.status_code == 200, r.text
    assert r.json() == {"total": 0, "publications": 0, "evenements": 0, "affaires": 0}


def test_le_compte_est_celui_du_bandeau(moteur):
    affaire_ouverte(moteur, "Coupure d'eau jeudi", categorie=ACTUALITE, epingle=True)
    affaire_ouverte(moteur, "Ravalement", categorie=ACTUALITE, epingle=True)
    affaire_ouverte(moteur, "Ancienne", categorie=ACTUALITE, epingle=True, archive_manuel=True)
    affaire_ouverte(moteur, "Non épinglée", categorie=ACTUALITE, epingle=False)
    #  Une affaire épinglée ouverte occupe le bandeau (#3653) ; close, archivée, non.
    affaire_ouverte(moteur, "Panne épinglée", epingle=True)
    affaire_ouverte(moteur, "Panne réparée", epingle=True, statut="résolu")
    affaire_ouverte(moteur, "Panne rangée", epingle=True, archive_manuel=True)
    affaire_ouverte(moteur, "Panne ordinaire", epingle=False)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    assert http.get(URL).json() == {
        "total": 3,
        "publications": 2,
        "evenements": 0,
        "affaires": 1,
    }
