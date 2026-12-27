"""Une ligne d'import de badge et ce qu'il est devenu depuis : la donnée et les gestes que partagent
les essais du détenteur (#4129) et ceux du bail et du lot (#4169)."""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot, TypeLot
from app.models.core import RoleUtilisateur, StatutImport, StatutUtilisateur, UserLot
from app.utils.rattachement_locataire import (
    delier_locataire,
    lier_locataire,
    rendre_acces_declares,
)
from app.utils.types_acces import TYPES_ACCES
from tests.aides_base import compte
from tests.aides_http import client_http

ROUTES = {"vigik": "imports-vigik", "telecommande": "imports"}


@pytest.fixture(name="http")
def http_fixture(moteur):
    return client_http(moteur, RoleUtilisateur.admin)[0]


@pytest.fixture(name="cas", params=sorted(TYPES_ACCES))
def cas_fixture(request, moteur) -> dict:
    """Une ligne résolue : Paul avait le badge, il est parti ; Luc l'a reçu depuis."""
    t = TYPES_ACCES[request.param]
    with Session(moteur) as s:
        comptes = {
            nom: compte(s, nom=nom, prenom="Paul", statut=StatutUtilisateur.locataire)
            for nom in ("Ancien", "Nouveau", "Durand")
        }
        lot, autre = (Lot(numero=n, type=TypeLot(sorted(t.types_lot)[0])) for n in ("12", "14"))
        s.add_all([lot, autre])
        s.flush()
        badge = t.modele(code="B1", lot_id=lot.id)
        s.add(badge)
        s.flush()
        lier_locataire(s, comptes["Ancien"].id, [lot])
        rendre_acces_declares(s, comptes["Ancien"].id, lot.id)
        delier_locataire(s, comptes["Ancien"].id, lot.id)
        champs = {t.colonne_import: badge.id, t.colonne_code_import: "B1"}
        ligne = t.modele_import(
            nom_proprietaire="DURAND",
            nom_locataire="ANCIEN",
            user_locataire_id=comptes["Ancien"].id,
            lot_id=lot.id,
            chez_locataire=True,
            statut=StatutImport.resolu,
            **champs,
        )
        s.add(ligne)
        s.commit()
        return {
            "type": t,
            "ligne": ligne.id,
            "badge": badge.id,
            "lot": lot.id,
            "autre": autre.id,
            **{nom: c.id for nom, c in comptes.items()},
        }


def main_du_badge(moteur, cas) -> tuple:
    with Session(moteur) as s:
        badge = s.get(cas["type"].modele, cas["badge"])
        return badge.user_id, badge.chez_locataire


def route_de(cas, geste="") -> str:
    return f"/acces/admin/{ROUTES[cas['type'].cle]}/{cas['ligne']}{geste}"


def corriger(http, cas, **change):
    """L'écran n'envoie que ce que le formulaire a changé."""
    reponse = http.patch(route_de(cas), json=change)
    assert reponse.status_code == 200, reponse.text


def lue(http, cas) -> dict:
    """La ligne telle que l'écran la montre."""
    lignes = http.get(f"/acces/admin/{ROUTES[cas['type'].cle]}").json()
    return next(ligne for ligne in lignes if ligne["id"] == cas["ligne"])


def bail_de(s, cas, qui, lot) -> LocationBail:
    """Un bail en cours, tel que l'écran du bailleur le crée : sans toucher au lien du lot."""
    bail = LocationBail(
        lot_id=cas[lot],
        bailleur_id=cas["Durand"],
        locataire_id=cas.get(qui),
        date_entree=date(2025, 1, 1),
    )
    s.add(bail)
    s.flush()
    return bail


def ligne_a_rattacher(moteur, cas) -> str:
    with Session(moteur) as s:
        ligne = s.get(cas["type"].modele_import, cas["ligne"])
        setattr(ligne, cas["type"].colonne_import, None)
        ligne.statut = StatutImport.en_attente
        ligne.user_proprietaire_id = cas["Durand"]
        s.commit()
        assert not s.exec(select(UserLot).where(UserLot.user_id == cas["Ancien"])).one().actif
    return route_de(cas, "/resoudre")


def seconde_ligne(moteur, cas, *, lot="autre", **champs) -> str:
    """Une autre ligne du fichier porte le même code ; rend sa route."""
    t = cas["type"]
    with Session(moteur) as s:
        ligne = t.modele_import(
            nom_proprietaire="MARTIN",
            lot_id=cas[lot],
            statut=StatutImport.en_attente,
            **{t.colonne_code_import: "B1"},
            **champs,
        )
        s.add(ligne)
        s.commit()
        return f"/acces/admin/{ROUTES[t.cle]}/{ligne.id}/resoudre"


REPRENDRE = [{"chez_locataire": False, "user_locataire_id": None}, {"refuse_par_locataire": True}]
