"""Les locataires qui se sont suivis sur un lot (#4323).

Demandé le 28/12/2026 : « garde un historique des locataires ». Rien de neuf ne s'enregistre : les
baux, en cours et terminés, disent déjà qui a loué quoi et quand ; celui qui louait sans bail se lit
à son lien, puis à la ligne qui l'a éteint (`utils/retour_lot`). Ici, une seule liste par lot, pour
le conseil — ce qu'il lisait jusque-là bail par bail.

Rien ne s'y garde plus longtemps qu'ailleurs : un bail effacé, ou une ligne purgée
(`utils/purge_historique_bail`), en sort avec sa source.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, NatureGeste, StatutBail
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.baux_en_cours import clause_en_attente
from app.utils.libelles_lot import nom_du_lot
from app.utils.locataire_du_bail import champs_du_locataire
from app.utils.noms import ANCIEN_RESIDENT, nom_affiche
from app.utils.recuperer import precharger
from app.utils.retour_lot import gestes_sans_bail, locataires_sans_bail
from app.utils.tri_naturel import cle_naturelle


class LocataireSuccessif(BaseModel):
    nom_affiche: str
    #: Vide : personne ne connaît cette date.
    depuis: Optional[date] = None
    jusqu_au: Optional[date] = None
    en_place: bool


class LocatairesDuLot(BaseModel):
    """Un lot qui a changé de locataire, du plus récent au plus ancien."""

    lot_id: int
    lot_nom: str
    locataires: list[LocataireSuccessif]


@dataclass
class _Passage:
    cle: str
    nom: str
    depuis: Optional[date]
    jusqu_au: Optional[date]
    en_place: bool

    def rang(self) -> tuple:
        """Ceux qui y sont, puis les départs du plus récent au plus ancien."""
        fin = self.jusqu_au or self.depuis or date.min
        return self.en_place, fin, self.depuis or date.min


def _passages(session: Session) -> dict[int, list[_Passage]]:
    par_lot: dict[int, list[_Passage]] = defaultdict(list)
    baux = session.exec(select(LocationBail).where(~clause_en_attente())).all()
    champs = champs_du_locataire(session, baux)
    for b in baux:
        en_place = b.statut != StatutBail.termine
        par_lot[b.lot_id].append(
            _Passage(
                champs[b.id]["locataire_cle"],
                champs[b.id]["locataire_nom_affiche"] or ANCIEN_RESIDENT,
                b.date_entree,
                b.date_sortie_reelle,
                en_place,
            )
        )
    lots = session.exec(select(Lot.id)).all()
    for lot_id, compte in locataires_sans_bail(session, list(lots)):
        nom = nom_affiche(compte.prenom, compte.nom)
        par_lot[lot_id].append(_Passage(f"compte:{compte.id}", nom, None, None, True))
    partis = [
        g
        for g in gestes_sans_bail(session)
        if g.locataire_id
        and g.geste in (NatureGeste.rendu_par_locataire.value, NatureGeste.retire.value)
    ]
    noms = {
        c.id: nom_affiche(c.prenom, c.nom)
        for c in precharger(session, Utilisateur, {g.locataire_id for g in partis})
    }
    for g in partis:
        par_lot[g.lot_id].append(
            _Passage(
                f"compte:{g.locataire_id}",
                noms.get(g.locataire_id, ANCIEN_RESIDENT),
                None,
                horloge.jour_civil(g.le),
                False,
            )
        )
    return par_lot


def _suite(passages: list[_Passage]) -> list[_Passage]:
    """Dans l'ordre ; deux passages voisins de la même personne n'en font qu'un : son bail ressaisi
    n'est pas un départ."""
    suite: list[_Passage] = []
    for p in sorted(passages, key=_Passage.rang, reverse=True):
        recent = suite[-1] if suite else None
        if recent and recent.cle == p.cle:
            recent.depuis = min((d for d in (recent.depuis, p.depuis) if d), default=None)
        else:
            suite.append(p)
    return suite


def lister(session: Session, langue: str) -> list[LocatairesDuLot]:
    """Chaque lot dont un locataire est parti, et tous ceux qui l'ont loué."""
    suites = {lot_id: _suite(p) for lot_id, p in _passages(session).items()}
    quittes = {i: s for i, s in suites.items() if any(not p.en_place for p in s)}
    lots = sorted(precharger(session, Lot, set(quittes)), key=lambda lot: cle_naturelle(lot.numero))
    return [
        LocatairesDuLot(
            lot_id=lot.id,
            lot_nom=nom_du_lot(lot, langue),
            locataires=[
                LocataireSuccessif(
                    nom_affiche=p.nom, depuis=p.depuis, jusqu_au=p.jusqu_au, en_place=p.en_place
                )
                for p in quittes[lot.id]
            ],
        )
        for lot in lots
    ]


__all__ = ["LocataireSuccessif", "LocatairesDuLot", "lister"]
