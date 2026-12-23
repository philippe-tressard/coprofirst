"""Le plan des lots tel qu'on le montre, et son enregistrement (#3930).

La règle d'affichage se calcule ICI (spec, règle 4) : le repère est tourné de son angle, y
passe vers le bas, et le dessin est cadré à partir de zéro. Le site et les apps n'ont qu'à
tracer les points servis, en mètres.

Seule la SITUATION est servie : ni personne ni tantième (spec, règle 3).
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.copropriete import Batiment
from app.models.plan import PlanBatiment, PlanRepere
from app.utils import horloge
from app.utils.batiments import libelle_batiment
from app.utils.plan import aires, geo
from app.utils.plan.atelier import recaler_les_niveaux
from app.utils.plan.sources import SOURCE, Candidats, Situation

Points = list[tuple[float, float]]

#: En dessous, un contour non rattaché est une annexe (abri, local à vélos, transformateur) :
#: le dessin ne le numérote pas, ses numéros couvriraient les bâtiments. Il reste dans la
#: liste, et se surligne quand on le choisit.
SURFACE_NOTABLE = 40.0


class ContourPlan(BaseModel):
    id: int
    #: L'identifiant de l'objet chez l'IGN.
    reference: str
    batiment_id: Optional[int] = None
    #: « Bât. A » — vide tant que le contour n'est rattaché à aucun bâtiment.
    libelle: str = ""
    points: Points
    #: Où poser le libellé.
    centre: tuple[float, float]
    #: L'emprise au sol, en m².
    surface: float
    #: Son rang, du plus grand au plus petit : « Contour 1 » est le plus grand.
    rang: int
    #: Porte son nom ou son numéro sur le dessin : le plus grand contour d'un bâtiment — un
    #: seul, que le cadastre l'ait coupé en deux ou non (#3979) —, ou un contour sans bâtiment
    #: assez grand pour en être un.
    notable: bool


class BatimentPlan(BaseModel):
    id: int
    libelle: str


class PlanResidence(BaseModel):
    situe: bool = False
    adresse_lue: str = ""
    angle: float = 0.0
    lu_le: Optional[datetime] = None
    source: str = SOURCE
    #: Les dimensions du dessin, en mètres.
    largeur: float = 0.0
    hauteur: float = 0.0
    parcelles: list[Points] = []
    contours: list[ContourPlan] = []
    #: Les bâtiments de la base, pour rattacher un contour.
    batiments: list[BatimentPlan] = []


class ParcelleCandidate(BaseModel):
    idu: str
    #: « AK 0590 »
    libelle: str
    contenance: int
    distance: float
    proposee: bool
    points: Points


class CandidatsPlan(BaseModel):
    adresse_lue: str
    source: str = SOURCE
    largeur: float
    hauteur: float
    #: Le point de l'adresse, à l'écran.
    adresse: tuple[float, float]
    parcelles: list[ParcelleCandidate]


def lire_plan(session: Session, langue: str) -> PlanResidence:
    """Le plan servi : contours tournés, cadrés, libellés dans la langue du lecteur."""
    batiments = session.exec(select(Batiment).order_by(Batiment.numero)).all()
    liste = [BatimentPlan(id=b.id, libelle=libelle_batiment(b, langue=langue)) for b in batiments]
    repere = session.exec(select(PlanRepere)).first()
    if repere is None:
        return PlanResidence(batiments=liste)
    lignes = list(session.exec(select(PlanBatiment).order_by(PlanBatiment.id)).all())
    parcelles = [[(float(x), float(y)) for x, y in p] for p in geo.points_de(repere.parcelles)]
    contours = [[(float(x), float(y)) for x, y in geo.points_de(c.contour)] for c in lignes]
    formes = [geo.a_l_ecran(f, repere.angle) for f in parcelles + contours]
    cadrees, largeur, hauteur = geo.cadrer(formes)
    libelles = {b.id: b.libelle for b in liste}
    ranges = sorted(
        (
            (round(abs(geo.aire(brut)), 1), ligne, points)
            for ligne, points, brut in zip(lignes, cadrees[len(parcelles) :], contours)
        ),
        key=lambda t: (-t[0], t[1].id),
    )
    #  Du plus petit au plus grand : le plus grand contour de chaque bâtiment reste.
    porte_le_nom = {ligne.batiment_id: ligne.id for _, ligne, _ in reversed(ranges)}
    return PlanResidence(
        situe=True,
        adresse_lue=repere.adresse_lue,
        angle=repere.angle,
        lu_le=repere.lu_le,
        largeur=largeur,
        hauteur=hauteur,
        parcelles=cadrees[: len(parcelles)],
        contours=[
            ContourPlan(
                id=ligne.id,
                reference=ligne.reference,
                batiment_id=ligne.batiment_id,
                libelle=libelles.get(ligne.batiment_id, ""),
                points=points,
                centre=aires.point_interieur(points, libelles.get(ligne.batiment_id, "")),
                surface=surface,
                rang=rang,
                notable=porte_le_nom[ligne.batiment_id] == ligne.id
                if ligne.batiment_id
                else surface >= SURFACE_NOTABLE,
            )
            for rang, (surface, ligne, points) in enumerate(ranges, start=1)
        ],
        batiments=liste,
    )


def candidats_a_l_ecran(trouves: Candidats) -> CandidatsPlan:
    """PURE. Les parcelles autour de l'adresse, nord en haut, pour que l'on choisisse."""
    proposees = set(trouves.proposees())
    formes = [geo.a_l_ecran(geo.en_metres(p.anneau, trouves.point), 0.0) for p in trouves.parcelles]
    cadrees, largeur, hauteur = geo.cadrer(formes + [[(0.0, 0.0)]])
    return CandidatsPlan(
        adresse_lue=trouves.adresse_lue,
        largeur=largeur,
        hauteur=hauteur,
        adresse=cadrees[-1][0],
        parcelles=[
            ParcelleCandidate(
                idu=p.idu,
                libelle=f"{p.section} {p.numero}".strip(),
                contenance=p.contenance,
                distance=p.distance,
                proposee=p.idu in proposees,
                points=points,
            )
            for p, points in zip(trouves.parcelles, cadrees)
        ],
    )


def enregistrer(session: Session, situation: Situation) -> None:
    """Remplace le repère et les contours. Relire la source ne défait pas le travail du
    gestionnaire : un contour relu sous la même référence IGN garde son rattachement, et le
    plan garde l'angle qu'il lui a donné (celui de la rue ne vaut qu'à la première lecture)."""
    ancien = session.exec(select(PlanRepere)).first()
    angle = ancien.angle if ancien else situation.angle
    if ancien:
        #  L'origine suit les parcelles choisies : les niveaux déjà dessinés s'y recalent.
        nouvelle = (situation.longitude, situation.latitude)
        recaler_les_niveaux(
            session, geo.en_metres([(ancien.longitude, ancien.latitude)], nouvelle)[0]
        )
    anciens = {
        ligne.reference: ligne.batiment_id
        for ligne in session.exec(select(PlanBatiment)).all()
        if ligne.reference
    }
    for ligne in session.exec(select(PlanBatiment)).all():
        session.delete(ligne)
    for repere in session.exec(select(PlanRepere)).all():
        session.delete(repere)
    session.flush()
    session.add(
        PlanRepere(
            longitude=situation.longitude,
            latitude=situation.latitude,
            angle=angle,
            adresse_lue=situation.adresse_lue,
            parcelles=json.dumps(situation.parcelles),
            lu_le=horloge.maintenant(),
        )
    )
    for reference, contour in situation.batiments:
        session.add(
            PlanBatiment(
                reference=reference,
                contour=json.dumps(contour),
                batiment_id=anciens.get(reference),
            )
        )
    session.commit()
