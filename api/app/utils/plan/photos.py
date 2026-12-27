"""Les photos des sous-sols et de leurs places, ouvertes depuis le schéma en coupe (#3856).

Une ligne par cible : un niveau de sous-sol, par son étage, ou un lot de sous-sol. Le fichier
entre par la porte commune (`POST /uploads/fichier`, `utils/images`) : réencodé en JPEG, redressé,
sans aucune métadonnée — ni lieu, ni date, ni appareil.

🔴 Une plaque d'immatriculation ou une personne peut s'y voir. Les photos se lisent donc au
conseil et à l'administration seuls (`visibility/fichiers.PORTEURS`), et l'écran prévient avant
l'envoi. Aucun floutage : une détection qui en manque une promettrait à tort. Le jour où le
schéma s'ouvrirait à d'autres lecteurs, ses photos ne suivraient pas.

L'écran envoie ce qu'il AJOUTE et ce qu'il RETIRE, jamais la liste entière : ouvert depuis ce
matin, il effacerait sinon la photo qu'un autre vient de déposer.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, select

from app.models.copropriete import Lot
from app.models.plan import PlanPhoto
from app.schemas_communs import CorpsRecu
from app.utils.fichiers import est_image
from app.utils.fichiers_sans_porteur import effacer_apres_validation
from app.utils.photos import parse_photos, photos_internes, photos_json

#: Une cible garde dix photos au plus — ce que l'écran annonce (`#lib/fichiers.MAX_FICHIERS`).
PHOTOS_MAX = 10


class RetouchePhotos(CorpsRecu):
    """Ce qu'on ajoute et ce qu'on retire, sur UNE cible : `etage` ou `lot_id`."""

    etage: Optional[int] = None
    lot_id: Optional[int] = None
    #: Des adresses rendues par `POST /uploads/fichier`.
    ajouter: list[str] = Field(default_factory=list, max_length=PHOTOS_MAX)
    retirer: list[str] = Field(default_factory=list, max_length=PHOTOS_MAX)


class PhotosCible(BaseModel):
    """Les photos de la cible après la retouche."""

    photos: list[str]


class TropDePhotos(Exception):
    """La cible en porterait plus de `PHOTOS_MAX`."""


class PhotosDuPlan(BaseModel):
    """Toutes les photos, rangées par cible — lues en une requête pour le schéma entier."""

    etages: dict[int, list[str]]
    lots: dict[int, list[str]]


def photos_du_plan(session: Session) -> PhotosDuPlan:
    etages: dict[int, list[str]] = defaultdict(list)
    lots: dict[int, list[str]] = defaultdict(list)
    for ligne in session.exec(select(PlanPhoto)).all():
        range_, cle = (etages, ligne.etage) if ligne.lot_id is None else (lots, ligne.lot_id)
        range_[cle] = parse_photos(ligne.photos_urls)
    return PhotosDuPlan(etages=etages, lots=lots)


def cible_du_sous_sol(session: Session, corps: RetouchePhotos) -> bool:
    """La cible est-elle un niveau de sous-sol où se trouve un lot, ou l'un de ces lots ?"""
    if corps.lot_id is not None:
        etage = session.exec(select(Lot.etage).where(Lot.id == corps.lot_id)).first()
        return etage is not None and etage < 0
    if corps.etage is None or corps.etage >= 0:
        return False
    return session.exec(select(Lot.id).where(Lot.etage == corps.etage)).first() is not None


def retoucher(session: Session, corps: RetouchePhotos) -> list[str]:
    """Retire puis ajoute, et valide. Lève `TropDePhotos` sans rien écrire.

    La ligne se crée puis se verrouille : deux envois à la même cible s'attendent, et le second
    lit ce que le premier a posé. Une ligne vidée reste : la supprimer la ferait disparaître sous
    le second, qui l'attendait.
    """
    session.exec(  # type: ignore[call-overload]
        insert(PlanPhoto).values(etage=corps.etage, lot_id=corps.lot_id).on_conflict_do_nothing()
    )
    ligne = session.exec(
        select(PlanPhoto)
        .where(
            PlanPhoto.lot_id == corps.lot_id
            if corps.lot_id is not None
            else PlanPhoto.etage == corps.etage
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    avant = parse_photos(ligne.photos_urls)
    gardees = [u for u in avant if u not in corps.retirer]
    neuves = [u for u in photos_internes(corps.ajouter) if est_image(u) and u not in gardees]
    photos = gardees + list(dict.fromkeys(neuves))
    if len(photos) > PHOTOS_MAX:
        session.rollback()
        raise TropDePhotos
    #  Seulement ce que CETTE cible portait : une adresse étrangère n'efface rien (#3832).
    effacer_apres_validation(session, [u for u in avant if u not in photos])
    ligne.photos_urls = photos_json(photos)
    session.add(ligne)
    session.commit()
    return photos


__all__ = [
    "PHOTOS_MAX",
    "PhotosCible",
    "PhotosDuPlan",
    "RetouchePhotos",
    "TropDePhotos",
    "cible_du_sous_sol",
    "photos_du_plan",
    "retoucher",
]
