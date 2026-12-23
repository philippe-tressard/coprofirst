"""Les contrôles de cohérence du plan des lots (#3931, spec §4).

Des ALERTES, jamais des refus : le règlement fait foi, le plan l'illustre. Elles vont à
l'administration seule, car l'une d'elles compare des surfaces à des tantièmes, que le plan ne
montre à personne.

- `lots_non_places` : un lot de la base qui n'est sur aucune zone ;
- `ecart_tantiemes` : la part de surface d'un lot s'écarte de sa part de tantièmes, parmi les
  lots de même nature du niveau. Un balcon compte à moitié, une terrasse ne compte pas ;
- `tantiemes_non_mesures` : la comparaison n'a pas pu se faire — ce n'est pas un « tout va bien » ;
- `place_loin` : une place ou une cave plus proche d'une autre circulation que de la sienne ;
- `colonne_decalee` : les cages d'une colonne ne se superposent pas ;
- `chevauchement`, `hors_contour` : deux zones l'une sur l'autre, une zone qui sort du niveau.

La clé de charges n'est écrite nulle part dans le code (`models/charges`) : on compare avec celle
qui donne une part à TOUS les lots comparés, et la plus large de celles-là.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Literal, Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.charges import QuotePartLot
from app.models.copropriete import Lot
from app.models.plan import NatureZone, PlanNiveau, PlanZone
from app.utils.batiments import libelle_batiment
from app.utils.etages import etage_label
from app.utils.libelles_lot import nature_ou_type, nom_du_lot
from app.utils.plan import aires, geo
from app.utils.plan.niveaux import (
    Points,
    anneaux,
    libelle_nature_zone,
    liste_des_niveaux,
    polygone,
    zones_des_niveaux,
)
from app.utils.tri_naturel import cle_naturelle

#: Au-delà, l'écart entre surface et tantièmes mérite un regard (15 %) — un point de départ,
#: à régler à l'usage (spec §4).
SEUIL_ECART = 0.15
#: Une place est mal desservie si une autre circulation est plus proche d'au moins cela (m).
ECART_CIRCULATION = 10.0
#: En dessous, deux zones se touchent sans se chevaucher (m²) : l'épaisseur d'un trait.
AIRE_NEGLIGEABLE = 0.3
#: Deux cages d'une colonne se superposent si la plus petite est couverte à ce point.
PART_SUPERPOSEE = 0.6
#: Combien vaut un mètre carré, selon ce qui prolonge le lot.
POIDS = {NatureZone.lot.value: 1.0, NatureZone.balcon.value: 0.5}

Code = Literal[
    "lots_non_places",
    "ecart_tantiemes",
    "tantiemes_non_mesures",
    "place_loin",
    "colonne_decalee",
    "chevauchement",
    "hors_contour",
]


class Alerte(BaseModel):
    code: Code
    niveau_id: Optional[int] = None
    #: « Bât. 1 (D), 2ème étage ».
    lieu: str = ""
    #: Ce que l'alerte vise : des lots (« Logement 12 ») ou des parties communes (« Cage »).
    objets: list[str] = []
    #: Les zones à montrer dans l'éditeur.
    zones: list[int] = []
    #: L'écart en pour cent (`ecart_tantiemes`), en mètres (`place_loin`), en m² sinon.
    mesure: Optional[float] = None


class ControlesPlan(BaseModel):
    alertes: list[Alerte]
    lots_places: int
    lots_total: int


def controler(session: Session, langue: str) -> ControlesPlan:
    """Toutes les alertes, niveau par niveau. Rien tant qu'aucun niveau n'est dessiné."""
    lots = list(session.exec(select(Lot)).all())
    resumes = liste_des_niveaux(session, langue)
    places = {lot for r in resumes for lot in r.lots}
    if not resumes:
        return ControlesPlan(alertes=[], lots_places=0, lots_total=len(lots))
    niveaux = {n.id: n for n in session.exec(select(PlanNiveau)).all()}
    zones, lots_de = zones_des_niveaux(session, list(niveaux))
    etages_du_lot: dict[int, int] = defaultdict(int)
    for r in resumes:
        for lot in r.lots:
            etages_du_lot[lot] += 1
    parts = _parts(session)
    alertes: list[Alerte] = _non_places(lots, places, langue)
    for r in resumes:
        releve = _Releve(f"{r.batiment}, {r.libelle}", niveaux[r.id], zones[r.id], lots_de, langue)
        alertes += releve.geometrie()
        alertes += releve.tantiemes(parts, {i for i, n in etages_du_lot.items() if n == 1})
        alertes += releve.dessertes()
    alertes += _colonnes(
        niveaux, zones, {r.id: f"{r.batiment}, {r.libelle}" for r in resumes}, langue
    )
    return ControlesPlan(alertes=alertes, lots_places=len(places), lots_total=len(lots))


def _parts(session: Session) -> dict[int, dict[int, int]]:
    """Par clé de charges, la part de chaque lot — sans les parts nulles."""
    parts: dict[int, dict[int, int]] = defaultdict(dict)
    for p in session.exec(select(QuotePartLot)).all():
        if p.numerateur > 0:
            parts[p.cle_id][p.lot_id] = p.numerateur
    return parts


def _non_places(lots: Iterable[Lot], places: set[int], langue: str) -> list[Alerte]:
    """Une alerte par étage d'un bâtiment : trois cents lignes ne se liraient pas."""
    groupes: dict[tuple, list[Lot]] = defaultdict(list)
    for lot in lots:
        if lot.id not in places:
            sous_sol = lot.etage is not None and lot.etage < 0
            groupes[(None if sous_sol else lot.batiment_id, lot.etage)].append(lot)
    alertes = []
    for (batiment_id, etage), membres in groupes.items():
        batiment = membres[0].batiment if batiment_id else None
        lieu = ", ".join(
            x
            for x in (
                libelle_batiment(batiment, langue=langue) if batiment else "",
                etage_label(etage, suffixe=True, langue=langue),
            )
            if x
        )
        membres.sort(key=lambda lot: cle_naturelle(lot.numero))
        alertes.append(
            Alerte(
                code="lots_non_places", lieu=lieu, objets=[nom_du_lot(m, langue) for m in membres]
            )
        )
    return sorted(alertes, key=lambda a: cle_naturelle(a.lieu))


class _Releve:
    """Un niveau et ses zones, lus une fois pour ses trois contrôles."""

    def __init__(
        self,
        lieu: str,
        niveau: PlanNiveau,
        zones: list[PlanZone],
        lots: dict[int, list[Lot]],
        langue: str,
    ):
        self.lieu, self.niveau, self.zones, self.langue = lieu, niveau, zones, langue
        self.lots = lots
        self.formes: dict[int, Points] = {z.id: polygone(z.contour) for z in zones}

    def _alerte(self, code: Code, zones: list[PlanZone], mesure: Optional[float] = None) -> Alerte:
        return Alerte(
            code=code,
            niveau_id=self.niveau.id,
            lieu=self.lieu,
            objets=[self._nom(z) for z in zones],
            zones=[z.id for z in zones],
            mesure=mesure,
        )

    def _nom(self, zone: PlanZone) -> str:
        noms = " + ".join(nom_du_lot(lot, self.langue) for lot in self.lots.get(zone.id, []))
        nature = libelle_nature_zone(zone.nature, self.langue)
        if zone.nature == NatureZone.lot.value:
            return noms or nature
        return f"{nature} ({noms})" if noms else nature

    def geometrie(self) -> list[Alerte]:
        alertes = []
        contours = anneaux(self.niveau.contours)
        for i, a in enumerate(self.zones):
            for b in self.zones[i + 1 :]:
                commune = aires.aire_commune([self.formes[a.id]], [self.formes[b.id]])
                if commune > AIRE_NEGLIGEABLE:
                    alertes.append(self._alerte("chevauchement", [a, b], round(commune, 1)))
            #  Un balcon dépasse de la façade, une terrasse occupe le toit de l'étage du dessous.
            if a.nature in (NatureZone.balcon.value, NatureZone.terrasse.value):
                continue
            forme = self.formes[a.id]
            dehors = abs(geo.aire(forme)) - aires.aire_commune([forme], contours)
            if dehors > AIRE_NEGLIGEABLE:
                alertes.append(self._alerte("hors_contour", [a], round(dehors, 1)))
        return alertes

    def _ensembles(self) -> list[tuple[list[Lot], list[PlanZone]]]:
        """Les lots réunis par une même zone, et toutes les zones de cet ensemble."""
        ensembles: list[tuple[set[int], dict[int, Lot], list[PlanZone]]] = []
        for zone in self.zones:
            membres = {lot.id: lot for lot in self.lots.get(zone.id, [])}
            if not membres:
                continue
            touches = [e for e in ensembles if e[0] & membres.keys()]
            ids, lots, zones = set(membres), dict(membres), [zone]
            for e in touches:
                ensembles.remove(e)
                ids, lots, zones = ids | e[0], lots | e[1], e[2] + zones
            ensembles.append((ids, lots, zones))
        return [(list(lots.values()), zones) for _, lots, zones in ensembles]

    def tantiemes(self, parts: dict[int, dict[int, int]], entiers: set[int]) -> list[Alerte]:
        """L'écart entre surface et tantièmes, parmi les lots de même nature du niveau.

        `entiers` : les lots dessinés sur un seul niveau. Un duplex a ses tantièmes pour deux
        étages : le comparer sur un seul ne dirait rien."""
        par_nature: dict[str, list[tuple[list[Lot], list[PlanZone], float]]] = defaultdict(list)
        for lots, zones in self._ensembles():
            if not all(lot.id in entiers for lot in lots):
                continue
            surface = sum(
                abs(geo.aire(self.formes[z.id])) * POIDS.get(z.nature, 0.0) for z in zones
            )
            if surface > 0:
                par_nature[nature_ou_type(lots[0])].append((lots, zones, surface))
        alertes = []
        for ensembles in par_nature.values():
            if len(ensembles) < 2:
                continue
            ids = {lot.id for lots, _, _ in ensembles for lot in lots}
            communes = [cle for cle in parts.values() if ids <= cle.keys()]
            if not communes:
                alertes.append(
                    self._alerte(
                        "tantiemes_non_mesures", [z for _, zones, _ in ensembles for z in zones]
                    )
                )
                continue
            cle = max(communes, key=len)
            total_surface = sum(s for _, _, s in ensembles)
            total_parts = sum(cle[i] for i in ids)
            for lots, zones, surface in ensembles:
                attendu = sum(cle[lot.id] for lot in lots) / total_parts
                ecart = surface / total_surface / attendu - 1
                if abs(ecart) > SEUIL_ECART:
                    alertes.append(self._alerte("ecart_tantiemes", zones, round(ecart * 100)))
        return alertes

    def dessertes(self) -> list[Alerte]:
        """Une place, une cave plus proche d'une autre circulation que de celle de la base."""
        cages: dict[int, list[Points]] = defaultdict(list)
        for z in self.zones:
            if z.circulation_perimetre_id:
                cages[z.circulation_perimetre_id].append(self.formes[z.id])
        alertes = []
        for z in self.zones:
            if z.nature != NatureZone.lot.value:
                continue
            for lot in self.lots.get(z.id, []):
                sienne = lot.circulation_perimetre_id
                if sienne not in cages or len(cages) < 2:
                    continue
                centre = aires.point_interieur(self.formes[z.id])
                distances = {
                    c: min(aires.distance(centre, f) for f in formes) for c, formes in cages.items()
                }
                ecart = distances[sienne] - min(d for c, d in distances.items() if c != sienne)
                if ecart > ECART_CIRCULATION:
                    alertes.append(self._alerte("place_loin", [z], round(distances[sienne])))
                    break
        return alertes


def _colonnes(niveaux, zones, lieux: dict[int, str], langue: str) -> list[Alerte]:
    """Les cages d'une colonne, comparées deux à deux d'un niveau au suivant."""
    colonnes: dict[int, list[tuple[PlanNiveau, PlanZone, Points]]] = defaultdict(list)
    for niveau_id, membres in zones.items():
        niveau = niveaux[niveau_id]
        for z in membres:
            if z.colonne is not None:
                forme = aires.vers_residence(
                    polygone(z.contour), (niveau.origine_x, niveau.origine_y), niveau.angle
                )
                colonnes[z.colonne].append((niveau, z, forme))
    alertes = []
    for cages in colonnes.values():
        cages.sort(key=lambda c: -c[0].etage)
        for (_, _, dessus), (niveau, zone, dessous) in zip(cages, cages[1:]):
            petite = min(abs(geo.aire(dessus)), abs(geo.aire(dessous)))
            if aires.aire_commune([dessus], [dessous]) < petite * PART_SUPERPOSEE:
                alertes.append(
                    Alerte(
                        code="colonne_decalee",
                        niveau_id=niveau.id,
                        lieu=lieux[niveau.id],
                        objets=[libelle_nature_zone(zone.nature, langue)],
                        zones=[zone.id],
                    )
                )
    return alertes
