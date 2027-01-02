"""Ce qu'un nouveau locataire demande dans « Mes lots », et les baux qui finissent ou attendent, pour
les tests de ses lots (#4456, #4482)."""

from __future__ import annotations

from datetime import timedelta

from sqlmodel import Session

from app.models.bailleur import LocationBail, StatutBail
from app.models.core import RoleUtilisateur, StatutUtilisateur, TypeLot
from app.utils import fin_de_bail, horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from tests.aides_horloge import figer
from tests.aides_http import client_http
from tests.aides_second_locataire import locataire, logement, lots_de


def inscrite(moteur, nom="Leroy", prenom="Zoé", **champs):
    """Zoé Leroy, ou un autre, inscrite : son client et son numéro."""
    return client_http(
        moteur,
        RoleUtilisateur.résident,
        nom=nom,
        prenom=prenom,
        statut=StatutUtilisateur.locataire,
        nom_proprietaire="Martin",
        **champs,
    )


def demander(http, lots):
    """Ces lots, dans l'ordre donné ; d'un ensemble, dans celui de leurs numéros."""
    ids = lots if isinstance(lots, list) else sorted(lots)
    return http.post("/lots/ma-location", json={"lot_ids": ids})


def proposes(http) -> set[int]:
    reponse = http.get("/lots/ma-location/propositions")
    assert reponse.status_code == 200, reponse.text
    servis = reponse.json()
    return {lot["id"] for n in ("appartement", "cave", "parking") for lot in servis[n]}


def un_logement_et_une_cave(s):
    return logement(s), logement(s, "14", TypeLot.cave)


def bail_qui_finit(s, lot, nom="Perrin", prenom="Marc", bailleur_id=None) -> LocationBail:
    """Un bail dont la sortie est écrite, dans dix jours."""
    partant = LocationBail(
        lot_id=lot.id,
        locataire_nom=nom,
        locataire_prenom=prenom,
        bailleur_id=bailleur_id,
        date_sortie_reelle=horloge.aujourd_hui() + timedelta(days=10),
        statut=StatutBail.en_cours_sortie,
    )
    s.add(partant)
    s.commit()
    return partant


def bail_qui_attend(
    s, lot, nom, prenom, bailleur_id=None, partant=("Perrin", "Marc")
) -> LocationBail:
    """Un partant dont la sortie est écrite, et l'arrivant déjà saisi à sa suite."""
    jour = bail_qui_finit(s, lot, *partant, bailleur_id).date_sortie_reelle
    arrivant = LocationBail(
        lot_id=lot.id,
        locataire_nom=nom,
        locataire_prenom=prenom,
        bailleur_id=bailleur_id,
        date_entree=jour + timedelta(days=1),
    )
    s.add(arrivant)
    s.commit()
    return arrivant


def le_jour_du_depart_passe(moteur, monkeypatch) -> None:
    """Le lendemain de cette sortie. L'heure avance avec le jour : un départ se reconnaît à ce qu'il
    suit la saisie de l'arrivant."""
    figer(monkeypatch, horloge.maintenant() + timedelta(days=11))
    with Session(moteur) as s:
        assert fin_de_bail.eteindre_les_baux_echus(s) == 1


def n_a_que_son_bail(s, qui: int, bail_ids: list[int], badges: list) -> None:
    assert {s.get(LocationBail, i).locataire_id for i in bail_ids} == {qui}
    assert lots_de(s, qui) == set()
    for badge in badges:
        s.refresh(badge)
        assert badge.user_id != qui


def passer(moteur, porte, lots, nom="Leroy", prenom="Zoé") -> int:
    """Cette personne s'inscrit, et passe par cette porte ; rend son numéro."""
    if porte == "mes lots":
        http, qui = inscrite(moteur, nom, prenom)
        demander(http, lots)
        return qui
    with Session(moteur) as s:
        elle = locataire(s, nom, prenom, cree_le=horloge.maintenant())
        auto_match_pour_utilisateur(elle, s)
        s.commit()
        return elle.id
