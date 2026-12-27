"""L'atelier du plan des lots : créer un niveau, l'enregistrer, reporter une cage (#3931).

Un niveau s'enregistre EN ENTIER, en une transaction : l'éditeur envoie ses contours et ses
zones tels qu'il les montre, dans le repère du niveau. `revision` protège du dernier qui
écrase : un éditeur ouvert avant l'enregistrement d'un autre est refusé (`NiveauDepasse`).

Une COLONNE est une cage qui se retrouve d'un niveau à l'autre. « Reporter » la pose sur tous
les niveaux dont le contour la contient, à la même place dans la résidence, quel que soit leur
repère ; un niveau neuf reçoit d'office les colonnes qui le traversent.
"""

from __future__ import annotations

import json
import math
from typing import Annotated, Optional

from pydantic import AfterValidator, Field, model_validator
from sqlmodel import Session, func, select

from app.models.copropriete import Lot
from app.models.perimetre import Perimetre
from app.models.plan import (
    NATURES_DE_CAGE,
    NATURES_DE_LOT,
    NatureSigne,
    NatureZone,
    PlanNiveau,
    PlanRepere,
    PlanZone,
    PlanZoneLot,
)
from app.schemas_communs import CorpsRecu
from app.utils.etages import ETAGE_MAX, ETAGE_MIN
from app.utils.plan import aires, geo
from app.utils.plan.niveaux import (
    Points,
    anneaux,
    contours_du_batiment,
    polygone,
    zones_des_niveaux,
)
from app.utils.plan.signes import SIGNES_ORIENTES, AngleSigne

#: Au-delà, ce n'est plus le niveau d'une résidence (mètres, nombre de zones).
COORDONNEE_MAX = 1_000.0
MAX_ZONES = 600
MAX_SIGNES = 200
#: Une cage est « sur » un niveau si au moins cette part de son aire tombe dans son contour.
PART_SUR_LE_NIVEAU = 0.5


class NiveauDepasse(Exception):
    """Le niveau a été enregistré par ailleurs depuis que l'éditeur l'a lu."""


class ReferenceInconnue(Exception):
    """Une zone désigne un lot ou une circulation que la base ne connaît pas."""


def _au_centimetre(point: tuple[float, float]) -> tuple[float, float]:
    if not all(math.isfinite(v) and abs(v) <= COORDONNEE_MAX for v in point):
        raise ValueError("Point hors du plan")
    return (round(point[0], 2), round(point[1], 2))


PointSaisi = Annotated[tuple[float, float], AfterValidator(_au_centimetre)]


def _d_une_vraie_surface(points: list) -> list:
    if abs(geo.aire(points)) < 0.01:
        raise ValueError("Une zone doit avoir une surface")
    return points


PolygoneSaisi = Annotated[
    list[PointSaisi], Field(min_length=3, max_length=100), AfterValidator(_d_une_vraie_surface)
]


#: Un texte écrit sur le dessin : ce qu'on voit d'un côté, le nom d'un local.
TexteCourt = Annotated[str, Field(max_length=40)]


class ZoneSaisie(CorpsRecu):
    nature: NatureZone
    nom: TexteCourt = ""
    points: PolygoneSaisi
    portes: list[PointSaisi] = Field(default=[], max_length=10)
    colonne: Optional[int] = Field(default=None, ge=1, le=1_000)
    circulation_perimetre_id: Optional[int] = None
    lot_ids: list[int] = Field(default=[], max_length=20)

    @model_validator(mode="after")
    def _selon_sa_nature(self):
        """Des lots sur une partie commune, un nom hors d'un local : sans objet, donc rien."""
        self.nom = self.nom.strip() if self.nature == NatureZone.local_technique else ""
        if self.nature not in NATURES_DE_LOT:
            self.lot_ids = []
        if self.nature not in NATURES_DE_CAGE:
            self.colonne = None
            self.circulation_perimetre_id = None
        self.lot_ids = list(dict.fromkeys(self.lot_ids))
        return self


class SigneSaisi(CorpsRecu):
    nature: NatureSigne
    point: PointSaisi
    angle: AngleSigne = 0

    @model_validator(mode="after")
    def _selon_sa_nature(self):
        if self.nature not in SIGNES_ORIENTES:
            self.angle = 0
        return self


class OrientationsSaisies(CorpsRecu):
    haut: TexteCourt = ""
    droite: TexteCourt = ""
    bas: TexteCourt = ""
    gauche: TexteCourt = ""


class NiveauSaisi(CorpsRecu):
    #: La révision que l'éditeur a lue.
    revision: int
    contours: list[PolygoneSaisi] = Field(min_length=1, max_length=20)
    orientations: OrientationsSaisies = OrientationsSaisies()
    zones: list[ZoneSaisie] = Field(default=[], max_length=MAX_ZONES)
    #: Absent, les signes du niveau restent : un éditeur ouvert avant eux ne les efface pas.
    signes: Optional[list[SigneSaisi]] = Field(default=None, max_length=MAX_SIGNES)


class NiveauNeuf(CorpsRecu):
    batiment_id: Optional[int] = None
    etage: int = Field(ge=ETAGE_MIN, le=ETAGE_MAX)
    #: Un niveau du même bâtiment, dont on reprend le dessin sans ses lots.
    copier_de: Optional[int] = None


def _repere_du_niveau(session: Session, neuf: NiveauNeuf, batis: list[Points]):
    """(origine, angle) : ceux d'un niveau du même bâtiment, sinon l'axe de ses murs."""
    frere = session.exec(
        select(PlanNiveau).where(PlanNiveau.batiment_id == neuf.batiment_id).order_by(PlanNiveau.id)
    ).first()
    if frere is not None:
        return (frere.origine_x, frere.origine_y), frere.angle
    repere = session.exec(select(PlanRepere)).first()
    x, y = geo.centre([p for contour in batis for p in contour])
    return (round(x, 2), round(y, 2)), aires.axe_des_murs(batis, repere.angle if repere else 0.0)


def niveau_existe(session: Session, neuf: NiveauNeuf) -> bool:
    return (
        session.exec(
            select(PlanNiveau.id)
            .where(PlanNiveau.batiment_id == neuf.batiment_id)
            .where(PlanNiveau.etage == neuf.etage)
        ).first()
        is not None
    )


def creer_niveau(
    session: Session, neuf: NiveauNeuf, batis: list[Points], modele: Optional[PlanNiveau]
) -> PlanNiveau:
    """Un niveau vide au contour du bâtiment, ou la copie d'un autre, sans ses lots.

    Une copie reprend tout, colonnes comprises. Un niveau vide reçoit les cages des colonnes
    qui le traversent : elles sont à la même place à tous les étages."""
    origine, angle = _repere_du_niveau(session, neuf, batis)
    niveau = PlanNiveau(
        batiment_id=neuf.batiment_id,
        etage=neuf.etage,
        origine_x=origine[0],
        origine_y=origine[1],
        angle=angle,
        contours=modele.contours
        if modele
        else json.dumps([aires.vers_niveau(c, origine, angle) for c in batis]),
        orientations=modele.orientations if modele else "{}",
        signes=modele.signes if modele else "[]",
    )
    session.add(niveau)
    session.flush()
    if modele:
        zones, _ = zones_des_niveaux(session, [modele.id])
        for z in zones[modele.id]:
            session.add(_copie(z, niveau.id, z.contour, z.portes))
    else:
        _poser_les_colonnes(session, niveau)
    session.commit()
    session.refresh(niveau)
    return niveau


def _copie(zone: PlanZone, niveau_id: int, contour: str, portes: str) -> PlanZone:
    return PlanZone(
        niveau_id=niveau_id,
        nature=zone.nature,
        nom=zone.nom,
        contour=contour,
        portes=portes,
        colonne=zone.colonne,
        circulation_perimetre_id=zone.circulation_perimetre_id,
    )


def _changer_de_repere(texte: str, source: PlanNiveau, cible: PlanNiveau) -> list:
    """Les points d'un niveau, dans le repère d'un autre — inchangés s'ils ont le même."""
    points = polygone(texte)
    d_ou = (source.origine_x, source.origine_y), source.angle
    vers = (cible.origine_x, cible.origine_y), cible.angle
    if d_ou == vers:
        return points
    return aires.vers_niveau(aires.vers_residence(points, *d_ou), *vers)


def _traverse(points: Points, niveau: PlanNiveau) -> bool:
    aire = abs(geo.aire(points))
    commune = aires.aire_commune([points], anneaux(niveau.contours))
    return aire > 0 and commune >= aire * PART_SUR_LE_NIVEAU


def _poser_les_colonnes(session: Session, niveau: PlanNiveau) -> None:
    niveaux = {n.id: n for n in session.exec(select(PlanNiveau)).all()}
    cages = session.exec(
        select(PlanZone).where(PlanZone.colonne != None).order_by(PlanZone.id)  # noqa: E711
    ).all()
    posees: set[int] = set()
    #  Le niveau le plus proche fait foi : c'est à lui que celui-ci ressemble.
    for z in sorted(cages, key=lambda z: abs(niveaux[z.niveau_id].etage - niveau.etage)):
        if z.colonne in posees:
            continue
        points = _changer_de_repere(z.contour, niveaux[z.niveau_id], niveau)
        if _traverse(points, niveau):
            portes = _changer_de_repere(z.portes, niveaux[z.niveau_id], niveau)
            session.add(_copie(z, niveau.id, json.dumps(points), json.dumps(portes)))
            posees.add(z.colonne)


def _inconnus(session: Session, modele, ids: set[int]) -> set[int]:
    return ids - set(session.exec(select(modele.id).where(modele.id.in_(ids))).all())


def enregistrer_niveau(session: Session, niveau: PlanNiveau, saisi: NiveauSaisi) -> None:
    """Remplace le dessin du niveau par celui de l'éditeur."""
    #  Relu SOUS VERROU : deux enregistrements au même instant se suivent, le second est refusé.
    session.refresh(niveau, with_for_update=True)
    if niveau.revision != saisi.revision:
        session.rollback()
        raise NiveauDepasse
    lots = {lot for z in saisi.zones for lot in z.lot_ids}
    noeuds = {z.circulation_perimetre_id for z in saisi.zones} - {None}
    if _inconnus(session, Lot, lots) or _inconnus(session, Perimetre, noeuds):
        session.rollback()
        raise ReferenceInconnue
    for zone in session.exec(select(PlanZone).where(PlanZone.niveau_id == niveau.id)).all():
        session.delete(zone)
    niveau.contours = json.dumps(saisi.contours)
    niveau.orientations = json.dumps(
        {cote: texte.strip() for cote, texte in saisi.orientations.model_dump().items()},
        ensure_ascii=False,
    )
    if saisi.signes is not None:
        niveau.signes = json.dumps([s.model_dump(mode="json") for s in saisi.signes])
    niveau.revision += 1
    session.add(niveau)
    session.flush()
    for z in saisi.zones:
        zone = PlanZone(
            niveau_id=niveau.id,
            nature=z.nature.value,
            nom=z.nom,
            contour=json.dumps(z.points),
            portes=json.dumps(z.portes),
            colonne=z.colonne,
            circulation_perimetre_id=z.circulation_perimetre_id,
        )
        session.add(zone)
        session.flush()
        for lot_id in z.lot_ids:
            session.add(PlanZoneLot(zone_id=zone.id, lot_id=lot_id))
    session.commit()


def reporter_cage(session: Session, cage: PlanZone) -> int:
    """Pose la cage sur tous les niveaux qu'elle traverse ; rend le nombre de niveaux touchés."""
    if cage.colonne is None:
        dernier = session.exec(select(func.max(PlanZone.colonne))).one()
        cage.colonne = (dernier or 0) + 1
        session.add(cage)
    niveaux = {n.id: n for n in session.exec(select(PlanNiveau)).all()}
    source = niveaux[cage.niveau_id]
    deja = {
        z.niveau_id: z
        for z in session.exec(select(PlanZone).where(PlanZone.colonne == cage.colonne)).all()
    }
    touches = 0
    for niveau in niveaux.values():
        if niveau.id == source.id:
            continue
        points = _changer_de_repere(cage.contour, source, niveau)
        ancienne = deja.get(niveau.id)
        if ancienne is None and not _traverse(points, niveau):
            continue
        contour = json.dumps(points)
        portes = json.dumps(_changer_de_repere(cage.portes, source, niveau))
        if ancienne is None:
            session.add(_copie(cage, niveau.id, contour, portes))
        else:
            #  Les portes d'une cage déjà posée sont les siennes : un sous-sol n'ouvre pas du
            #  même côté qu'un palier.
            ancienne.contour = contour
            ancienne.nature = cage.nature
            ancienne.circulation_perimetre_id = cage.circulation_perimetre_id
            session.add(ancienne)
        niveau.revision += 1
        session.add(niveau)
        touches += 1
    source.revision += 1
    session.add(source)
    session.commit()
    return touches


def recaler_les_niveaux(session: Session, decalage: tuple[float, float]) -> None:
    """La résidence relue a une autre origine : les niveaux restent où ils étaient au sol."""
    for niveau in session.exec(select(PlanNiveau)).all():
        niveau.origine_x = round(niveau.origine_x + decalage[0], 2)
        niveau.origine_y = round(niveau.origine_y + decalage[1], 2)
        session.add(niveau)


__all__ = [
    "NiveauDepasse",
    "NiveauNeuf",
    "NiveauSaisi",
    "ReferenceInconnue",
    "contours_du_batiment",
    "creer_niveau",
    "enregistrer_niveau",
    "niveau_existe",
    "recaler_les_niveaux",
    "reporter_cage",
]
