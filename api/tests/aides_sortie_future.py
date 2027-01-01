"""La situation des tests d'une sortie à venir (#4132) : un lot loué, son badge, et l'horloge."""

from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

import pytest

from app.models.bailleur import LocationBail
from app.models.core import TypeLien
from app.routers.bailleur.acces import TransfertAccesIn, transferer_acces
from app.routers.bailleur.arrivants import (
    ArrivantCreate,
    enregistrer_arrivant,
    terminer_arrivant,
)
from app.routers.bailleur.baux import terminer_bail
from app.routers.bailleur.commun import BailTerminer
from app.utils import horloge
from app.utils.porteurs_acces import porteurs
from app.utils.retour_lot import lots_loues
from tests.aides_base import compte
from tests.aides_horloge import figer
from tests.aides_location import (
    conseil,
    lot_neuf,
    rattacher_au_lot,
    vigik_du_lot,
)
from tests.conftest import requete_de_test

AUJOURD_HUI = date(2027, 3, 5)
DEPART = date(2027, 3, 31)
#: Le jour de sortie est compris : tout s'éteint la nuit suivante.
LENDEMAIN = date(2027, 4, 1)
REQUETE = requete_de_test("/bailleur/arrivants")


@pytest.fixture(name="le")
def fixture_le(monkeypatch):
    """`le(jour)` : on est ce jour-là, à Paris."""

    def poser(jour: date) -> None:
        monkeypatch.setattr(horloge, "aujourd_hui", lambda: jour)
        midi = datetime(jour.year, jour.month, jour.day, 11, 0)
        figer(monkeypatch, midi)

    poser(AUJOURD_HUI)
    return poser


def locataire_inscrit(session, nom: str):
    return compte(session, prefixe=nom.lower(), nom=nom, statut="locataire")


def saisir_arrivant(session, cs, lots, locataire, entree=date(2025, 1, 1)) -> list[LocationBail]:
    saisie = ArrivantCreate(
        lot_ids=[lot.id for lot in lots], locataire_id=locataire.id, date_entree=entree
    )
    servis = enregistrer_arrivant(REQUETE, saisie, cs, session)
    return [session.get(LocationBail, b.id) for b in servis]


@pytest.fixture(name="loue")
def fixture_loue(session, le):
    """Un appartement loué : son bailleur, son locataire en place, le badge que tient celui-ci."""
    cs, lot = conseil(session), lot_neuf(session, "41")
    lot.type = "appartement"
    session.add(lot)
    bailleur = compte(session, nom="DURANDAL", statut="copropriétaire_bailleur")
    rattacher_au_lot(session, bailleur, lot, TypeLien.bailleur)
    ancien = locataire_inscrit(session, "Ancien")
    rattacher_au_lot(session, ancien, lot, TypeLien.locataire)
    (bail,) = saisir_arrivant(session, cs, [lot], ancien)
    badge = vigik_du_lot(session, lot, "S-41")
    transferer_acces(bail.id, TransfertAccesIn(vigik_ids=[badge.id]), bailleur, session)

    return SimpleNamespace(cs=cs, lot=lot, bailleur=bailleur, ancien=ancien, bail=bail, badge=badge)


def a_tout(session, personne, lot, badge) -> bool:
    """Cette personne a-t-elle le lot ET le badge ? Un seul des deux est un défaut."""
    a_le_lot = lot.id in lots_loues(session, personne.id)
    a_le_badge = personne.id in porteurs(session, badge)
    assert a_le_lot == a_le_badge, (a_le_lot, a_le_badge)
    return a_le_lot


def terminer_le_bail(session, s, jour, par="bailleur"):
    if par == "bailleur":
        return terminer_bail(s.bail.id, BailTerminer(date_sortie_reelle=jour), s.bailleur, session)
    return terminer_arrivant(s.bail.id, BailTerminer(date_sortie_reelle=jour), s.cs, session)
