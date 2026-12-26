"""L'aide à la saisie : proposer le découpage d'un étage par les tantièmes (#3932, spec §5).

Rien ne s'écrit ici. L'éditeur envoie son dessin EN COURS — contour, couloir, cages, balcons — et
l'ordre des lots de chaque côté du couloir ; il reçoit des zones à montrer, que l'on garde ou non.
Sans ordre, l'API en propose un : celui des lots déjà dessinés, sinon celui des numéros.

Ce qui est remplacé est dit (`remplacees`) : les zones des lots placés, et celles qui attendent un
lot. Toute autre zone est gardée, et la proposition la contourne.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, select

from app.models.copropriete import Lot
from app.models.plan import NatureZone, PlanNiveau, PlanZone, PlanZoneLot
from app.schemas_communs import CorpsRecu
from app.utils.libelles_lot import nature_ou_type
from app.utils.plan import aires, geo
from app.utils.plan.atelier import MAX_ZONES, PolygoneSaisi, ReferenceInconnue, ZoneSaisie
from app.utils.plan.decoupage import Demande, Etage, PlaceInsuffisante
from app.utils.plan.niveaux import cle_du_numero, lots_a_portee, noms_des_lots
from app.utils.plan.tantiemes import (
    POIDS,
    SEUIL_ECART,
    Parts,
    ecarts,
    ensembles_de_lots,
    parts_de_charges,
)

#: Ce qui sépare les deux rangées : le plus grand couloir, à défaut le hall, à défaut le sas.
SEPARATEURS = (NatureZone.couloir, NatureZone.hall, NatureZone.sas)

#: Des lots réunis, qui ne font qu'une zone. Un lot seul est un ensemble d'un lot.
Ensemble = list[int]


class DecoupageDemande(CorpsRecu):
    """Le dessin en cours, et l'ordre des lots de chaque côté du couloir."""

    contours: list[PolygoneSaisi] = Field(min_length=1, max_length=20)
    zones: list[ZoneSaisie] = Field(default=[], max_length=MAX_ZONES)
    #: Les deux rangées : au-dessus et au-dessous d'un couloir couché, à gauche et à droite d'un
    #: couloir debout. Absentes : l'API les propose.
    rangees: Optional[tuple[list[Ensemble], list[Ensemble]]] = None

    @field_validator("rangees")
    @classmethod
    def _chaque_lot_une_fois(cls, rangees):
        lots = [lot for rangee in rangees or () for ensemble in rangee for lot in ensemble]
        if len(lots) > MAX_ZONES or len(lots) != len(set(lots)):
            raise ValueError("Un lot ne se place qu'une fois")
        if any(not ensemble for rangee in rangees or () for ensemble in rangee):
            raise ValueError("Un ensemble réunit au moins un lot")
        return rangees


class LotDuDecoupage(BaseModel):
    """Un lot de la proposition — ou des lots réunis."""

    lot_ids: list[int]
    nom: str
    #: La surface dessinée, en m², sans balcon ni terrasse.
    surface: float
    #: L'écart aux tantièmes en pour cent, comme l'alerte `ecart_tantiemes` — nul s'il ne se
    #: mesure pas : un lot sans tantièmes, dessiné aussi à un autre étage, ou seul de sa nature.
    ecart: Optional[int] = None
    #: L'écart dépasse le seuil des contrôles : il y sera une alerte.
    a_verifier: bool = False
    #: Pourquoi sa surface est estimée autrement.
    reserve: Optional[Literal["sans_tantiemes", "autre_niveau"]] = None


class DecoupagePropose(BaseModel):
    #: Un couloir couché sépare une rangée au-dessus et une au-dessous ; debout, gauche et droite.
    horizontal: bool
    #: Faux : aucun couloir, hall ni sas n'est dessiné.
    couloir: bool
    #: Faux : aucune clé de charges ne couvre la plupart des lots, les surfaces sont égales.
    tantiemes: bool
    #: Faux : la place manque pour ces lots, rangés ainsi. L'ordre essayé est rendu, sans zones :
    #: c'est lui que l'on corrige.
    tient: bool
    rangees: tuple[list[LotDuDecoupage], list[LotDuDecoupage]]
    #: Les zones à dessiner, prêtes pour l'enregistrement.
    zones: list[ZoneSaisie]
    #: Le rang, dans les zones envoyées, de celles que la proposition remplace.
    remplacees: list[int]
    #: Ce qui reste sans zone dans le contour, en m².
    surface_libre: float


def proposer(
    session: Session, niveau: PlanNiveau, demande: DecoupageDemande, langue: str
) -> DecoupagePropose:
    """Le découpage de l'étage, sans rien enregistrer."""
    lots = {lot.id: lot for lot in lots_a_portee(session, niveau)}
    gardees = [z for z in demande.zones if z.nature != NatureZone.lot]
    separateur = _separateur(gardees)
    libre = Etage(demande.contours, separateur, [z.points for z in gardees])
    ailleurs = _etages_ailleurs(session, niveau)
    parts = parts_de_charges(session)
    if demande.rangees is None:
        rangees = _rangees_proposees(niveau, demande.zones, lots, libre, parts, ailleurs)
    else:
        rangees = demande.rangees
    places = {lot for rangee in rangees for ensemble in rangee for lot in ensemble}
    if places - lots.keys():
        raise ReferenceInconnue
    remplacees = [
        i
        for i, z in enumerate(demande.zones)
        if places and z.nature == NatureZone.lot and (not z.lot_ids or places & set(z.lot_ids))
    ]
    gardees = [z for i, z in enumerate(demande.zones) if i not in remplacees]
    etage = Etage(demande.contours, separateur, [z.points for z in gardees])
    poids = _Poids(places, parts, ailleurs)
    demandes = tuple(
        [Demande(poids.de(e), _dehors(gardees, e)) for e in rangee] for rangee in rangees
    )
    tient = True
    try:
        decoupe = etage.decouper(demandes) if places else ([], [])
    except PlaceInsuffisante:
        tient, remplacees = False, []
        decoupe = tuple([[] for _ in rangee] for rangee in rangees)
    zones = [
        ZoneSaisie(nature=NatureZone.lot, points=points, lot_ids=ensemble)
        for rangee, formes in zip(rangees, decoupe)
        for ensemble, polygones in zip(rangee, formes)
        for points in polygones
    ]
    surfaces = [[sum(abs(geo.aire(p)) for p in formes) for formes in cote] for cote in decoupe]
    mesures = _ecarts([*gardees, *zones], lots, poids) if tient else {}
    return DecoupagePropose(
        horizontal=etage.horizontal,
        couloir=separateur is not None,
        tantiemes=poids.connus,
        tient=tient,
        rangees=tuple(
            [
                LotDuDecoupage(
                    lot_ids=ensemble,
                    nom=noms_des_lots([lots[i] for i in ensemble], langue),
                    surface=round(surface, 1),
                    ecart=round(mesures[ensemble[0]] * 100) if ensemble[0] in mesures else None,
                    a_verifier=abs(mesures.get(ensemble[0], 0)) > SEUIL_ECART,
                    reserve=poids.reserve(ensemble),
                )
                for ensemble, surface in zip(rangee, cote)
            ]
            for rangee, cote in zip(rangees, surfaces)
        ),
        zones=zones,
        remplacees=remplacees,
        surface_libre=round(max(0.0, etage.aire_libre - sum(map(sum, surfaces))), 1),
    )


def _separateur(zones: list[ZoneSaisie]):
    for nature in SEPARATEURS:
        formes = [z.points for z in zones if z.nature == nature]
        if formes:
            return max(formes, key=lambda f: abs(geo.aire(f)))
    return None


def _etages_ailleurs(session: Session, niveau: PlanNiveau) -> dict[int, int]:
    """Par lot, le nombre d'AUTRES niveaux où il est dessiné : un duplex s'y partage."""
    niveaux: dict[int, set[int]] = defaultdict(set)
    for lot_id, niveau_id in session.exec(
        select(PlanZoneLot.lot_id, PlanZone.niveau_id)
        .join(PlanZone, PlanZone.id == PlanZoneLot.zone_id)
        .where(PlanZone.niveau_id != niveau.id)
    ).all():
        niveaux[lot_id].add(niveau_id)
    return {lot: len(ids) for lot, ids in niveaux.items()}


class _Poids:
    """Ce que pèse chaque lot dans le partage de l'étage.

    La clé est celle qui couvre le plus de ces lots, la plus large à égalité ; en dessous de la
    moitié, elle ne dit rien de l'étage. Un lot qu'elle ignore pèse la moyenne des autres."""

    def __init__(self, places: set[int], parts: Parts, ailleurs: dict[int, int]):
        self.parts, self.ailleurs = parts, ailleurs
        cle = max(parts.values(), key=lambda c: (len(places & c.keys()), len(c)), default={})
        connus = places & cle.keys()
        self.connus = 2 * len(connus) > len(places)
        self._cle = cle if self.connus else {}
        #  Un duplex a ses tantièmes pour tous ses étages : une part pour celui-ci.
        etage = {lot: self._cle[lot] / (1 + ailleurs.get(lot, 0)) for lot in connus if self.connus}
        self._poids = etage
        self._moyenne = sum(etage.values()) / len(etage) if etage else 1.0

    def de(self, ensemble: Ensemble) -> float:
        return sum(self._poids.get(lot, self._moyenne) for lot in ensemble)

    def reserve(self, ensemble: Ensemble) -> Optional[str]:
        if self.connus and any(lot not in self._cle for lot in ensemble):
            return "sans_tantiemes"
        if any(self.ailleurs.get(lot) for lot in ensemble):
            return "autre_niveau"
        return None


def _dehors(gardees: list[ZoneSaisie], ensemble: Ensemble) -> float:
    """Ce qu'un lot a déjà : ses balcons, pour moitié. Une terrasse ne compte pas."""
    return sum(
        abs(geo.aire(z.points)) * POIDS.get(z.nature.value, 0.0)
        for z in gardees
        if set(z.lot_ids) & set(ensemble)
    )


def _ecarts(zones: list[ZoneSaisie], lots: dict[int, Lot], poids: _Poids) -> dict[int, float]:
    """L'écart de chaque lot du dessin gardé : entre lots de même nature, ceux qu'on laisse hors
    du découpage compris, comme l'alerte des contrôles — et sans ceux dont les tantièmes ne disent
    pas la surface d'ici."""
    par_nature: dict[str, list[tuple[Ensemble, float]]] = defaultdict(list)
    dessinees = ((z, [i for i in z.lot_ids if i in lots]) for z in zones)
    for ensemble, siennes in ensembles_de_lots(dessinees):
        surface = sum(abs(geo.aire(z.points)) * POIDS.get(z.nature.value, 0.0) for z in siennes)
        if surface and poids.connus and poids.reserve(ensemble) is None:
            par_nature[nature_ou_type(lots[ensemble[0]])].append((ensemble, surface))
    mesures: dict[int, float] = {}
    for membres in par_nature.values():
        valeurs = ecarts([(set(e), s) for e, s in membres], poids.parts)
        if len(membres) > 1 and valeurs:
            mesures |= {lot: v for (e, _), v in zip(membres, valeurs) for lot in e}
    return mesures


def _rangees_proposees(
    niveau: PlanNiveau, zones: list[ZoneSaisie], lots: dict[int, Lot], etage: Etage, parts, ailleurs
) -> tuple[list[Ensemble], list[Ensemble]]:
    """L'ordre des lots déjà dessinés ; les autres lots de l'étage suivent celui des numéros.

    Un étage vide se lit comme on en fait le tour : une rangée à l'aller, l'autre au retour. On
    change de rangée là où les surfaces tombent le plus juste."""
    dessines: tuple[list, list] = ([], [])
    vus: set[int] = set()
    for zone in zones:
        ensemble = [i for i in zone.lot_ids if i in lots and i not in vus]
        if zone.nature != NatureZone.lot or not ensemble:
            continue
        vus |= set(ensemble)
        cote, long = etage.situer(aires.point_interieur(zone.points))
        dessines[cote].append((long, ensemble))
    rangees = tuple([e for _, e in sorted(cote)] for cote in dessines)
    restants = sorted(
        (lot for lot in lots.values() if lot.etage == niveau.etage and lot.id not in vus),
        key=cle_du_numero,
    )
    poids = _Poids(vus | {lot.id for lot in restants}, parts, ailleurs)

    def perdue(essai) -> float:
        surface = etage.mal_attribuee(
            tuple([Demande(poids.de(e)) for e in rangee] for rangee in essai)
        )
        return round(surface) if math.isfinite(surface) else surface

    if vus:
        for lot in restants:
            #  Du côté où les surfaces tombent le plus juste, donc jamais là où il n'y a rien ; à
            #  égalité, le moins rempli.
            essais = [([*rangees[0], [lot.id]], rangees[1]), (rangees[0], [*rangees[1], [lot.id]])]
            pesees = [sum(poids.de(e) for e in rangee) for rangee in rangees]
            cote = min((0, 1), key=lambda c: (perdue(essais[c]), pesees[c]))
            rangees = essais[cote]
        return rangees
    aller = [[lot.id] for lot in restants]
    tours = [(aller[:k], aller[k:][::-1]) for k in range(len(aller) + 1)]
    #  À égalité, le tour le mieux partagé en nombre.
    rang = min(
        range(len(tours)),
        key=lambda k: (perdue(tours[k]), abs(2 * k - len(aller))),
    )
    return tours[rang]
