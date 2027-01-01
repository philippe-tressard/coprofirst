"""Un logement, ses locataires et la route du conseil, pour les tests du second locataire (#4323)."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlmodel import select

from app.models.core import (
    ConfigSite,
    LotImport,
    Notification,
    RoleUtilisateur,
    StatutUtilisateur,
    TypeLien,
    TypeLot,
    UserLot,
    Utilisateur,
)
from app.utils import horloge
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


def logement(s, numero="12", nature=TypeLot.appartement):
    lot = lot_neuf(s, numero)
    lot.type = nature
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


def bailleur(s, *lots) -> int:
    b = compte(s, nom="Martin", prenom="Paul", statut=StatutUtilisateur.copropriétaire_bailleur)
    for lot in lots:
        s.add(UserLot(user_id=b.id, lot_id=lot.id, type_lien=TypeLien.bailleur, actif=True))
    s.commit()
    return b.id


def gestionnaire(s) -> int:
    g = compte(s, nom="Site", prenom="Alix", roles_json=RoleUtilisateur.admin.value)
    g.role = RoleUtilisateur.admin
    s.add(g)
    s.add(ConfigSite(cle="site_manager_user_id", valeur=str(g.id)))
    s.commit()
    return g.id


def nouveau(s, **champs) -> Utilisateur:
    return locataire(s, "Leroy", "Zoé", cree_le=horloge.maintenant(), **champs)


def lots_de(s, qui: int) -> set[int]:
    return {
        ul.lot_id for ul in s.exec(select(UserLot).where(UserLot.user_id == qui, UserLot.actif))
    }


def alertes(s, titre="Second locataire à confirmer") -> list[str]:
    """Ce que le gestionnaire du site en a reçu."""
    return [n.corps for n in s.exec(select(Notification)).all() if n.titre == titre]
