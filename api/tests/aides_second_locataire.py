"""Un logement, ses locataires et la route du conseil, pour les tests du second locataire (#4323)."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutUtilisateur,
    TypeLot,
    Utilisateur,
)
from app.utils.rattachement_locataire import lier_locataire
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_location import lot_neuf

ROUTE = "/admin/seconds-locataires"
IL_Y_A_LONGTEMPS = datetime(2020, 1, 15)
PROPRIETAIRE = "MARTIN Paul"


@pytest.fixture(name="cs")
def cs_fixture(moteur):
    """Le conseil syndical, devant l'API."""
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def au_fichier(s, lot, proprietaire=PROPRIETAIRE) -> None:
    """Le fichier des lots dit à qui est ce lot."""
    s.add(
        LotImport(numero=lot.numero, type_raw="AP", nom_coproprietaire=proprietaire, lot_id=lot.id)
    )
    s.commit()


def logement(s, numero="12"):
    lot = lot_neuf(s, numero)
    lot.type = TypeLot.appartement
    s.add(lot)
    au_fichier(s, lot)
    return lot


def locataire(s, nom="Durand", prenom="Luc", *lots, **champs) -> Utilisateur:
    """Un locataire inscrit ; `lots` : ceux qu'il a, badges compris."""
    qui = compte(
        s,
        nom=nom,
        prenom=prenom,
        **{
            "statut": StatutUtilisateur.locataire,
            "nom_proprietaire": "Martin",
            "cree_le": IL_Y_A_LONGTEMPS,
            **champs,
        },
    )
    if lots:
        lier_locataire(s, qui.id, list(lots))
        s.commit()
    return qui


def lire(cs) -> list[dict]:
    reponse = cs.get(ROUTE)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def refs(cas: dict) -> dict:
    return {"ancien": cas["ancien"]["ref"], "nouveau": cas["nouveau"]["ref"]}
