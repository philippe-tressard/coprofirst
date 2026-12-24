"""PURE. Découper un étage entre ses lots, d'après leurs tantièmes (#3932, spec §5).

Le couloir sépare deux RANGÉES de lots. Chaque rangée est une suite de tronçons d'un seul tenant :
une cage qui va du couloir à la façade l'interrompt, et aucun lot n'enjambe une cage. On cherche :

1. **où passe la limite entre les deux rangées** au-delà des bouts du couloir — les seules libertés
   qu'un couloir dessiné laisse —, en réglant un bout puis l'autre jusqu'à ne plus rien gagner ;
2. **quels lots vont dans quel tronçon**, sans changer leur ordre ;
3. **où couper** dans chaque tronçon : l'aire avance avec le couloir, la coupe s'y lit.

C'est un premier jet que l'on corrige, jamais une mesure : les coupes se posent sur la grille de
l'éditeur ou sur un angle de mur voisin. L'écart qui reste se mesure à part (`tantiemes`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property
from itertools import accumulate
from typing import Callable, Optional, Sequence

from app.utils.plan.aires import EPSILON, intervalles
from app.utils.plan.bandes import PRESQUE, Trapeze, passage, polygones, trapezes
from app.utils.plan.geo import Point, aire

#: La grille de l'éditeur (`front/src/lib/plan/formes.ts`), en mètres.
PAS = 0.1
#: Un angle de mur plus proche que cela attire la coupe : un décroché de 15 cm n'est pas un mur.
ATTRACTION = 0.2
#: Plus mince, ce qui reste entre une cage et un mur n'est pas un bout de logement (m).
MINCE = 0.3
#: Moins large, on ne passe pas : la rangée s'interrompt là (m).
PASSAGE = 1.0
#: Un morceau plus petit ne se dessine pas (m²).
AIRE_MINIMALE = 0.5
#: Deux limites qui se valent à cela près : la plus proche du milieu du couloir l'emporte (m²).
GAIN_NEGLIGEABLE = 0.5


class PlaceInsuffisante(Exception):
    """Un lot n'a reçu aucune surface : sa rangée est pleine, ou n'existe pas."""


@dataclass(frozen=True)
class Demande:
    """Ce qu'un lot (ou des lots réunis) attend : un poids, et ce qu'il a déjà dehors (m²)."""

    poids: float
    dehors: float = 0.0


Rangees = tuple[Sequence[Demande], Sequence[Demande]]
Troncon = list[Trapeze]


class Etage:
    """La surface libre d'un étage, de part et d'autre de son couloir."""

    def __init__(
        self,
        contours: Sequence[Sequence[Point]],
        couloir: Optional[Sequence[Point]],
        obstacles: Sequence[Sequence[Point]],
    ):
        repere = [couloir] if couloir else contours
        xs = [p[0] for anneau in repere for p in anneau]
        ys = [p[1] for anneau in repere for p in anneau]
        #: Le couloir va de gauche à droite ; sinon, de haut en bas.
        self.horizontal = max(xs) - min(xs) >= max(ys) - min(ys)
        self._couloir = [self._tourner(couloir)] if couloir else []
        pleins = [self._tourner(c) for c in contours]
        creux = self._couloir + [self._tourner(o) for o in obstacles]
        self.libres = [t for t in trapezes(pleins, creux) if t.hauteur >= MINCE]
        self._travers = [p[0] for anneau in self._couloir or pleins for p in anneau]
        self._long = [p[1] for anneau in self._couloir for p in anneau]

    def _tourner(self, points: Sequence[Point]) -> list[Point]:
        """Au repère du balayage `(en travers, le long)`, et retour : le même geste."""
        return [(y, x) for x, y in points] if self.horizontal else [(x, y) for x, y in points]

    @property
    def aire_libre(self) -> float:
        return sum(t.aire for t in self.libres)

    def situer(self, point: Point) -> tuple[int, float]:
        """De quel côté du couloir est un point, et où le long de lui."""
        ((travers, long),) = self._tourner([point])
        bornes = self._au_couloir(long)
        milieu = sum(bornes) / 2 if bornes else self._milieu
        return (0 if travers < milieu else 1), long

    @cached_property
    def _milieu(self) -> float:
        return (min(self._travers) + max(self._travers)) / 2

    def _au_couloir(self, long: float) -> Optional[tuple[float, float]]:
        traverses = intervalles(self._couloir, long)
        return (traverses[0][0], traverses[-1][1]) if traverses else None

    @cached_property
    def _parties(self) -> tuple[tuple[Troncon, Troncon], Troncon, Troncon]:
        """Ce qui borde le couloir, de chaque côté, puis ce qui est avant et après lui."""
        bords: tuple[Troncon, Troncon] = ([], [])
        avant: Troncon = []
        apres: Troncon = []
        for t in self.libres:
            long = (t.debut + t.fin) / 2
            couloir = self._au_couloir(long)
            if couloir:
                bords[0 if sum(t.bords(long)) / 2 < couloir[0] else 1].append(t)
            elif not self._long or long < min(self._long):
                avant.append(t)
            else:
                apres.append(t)
        return bords, avant, apres

    def _limites(self, bout: Troncon, seule: Optional[int]) -> list[float]:
        """Où la limite entre les rangées peut passer à un bout : du plus au moins naturel.

        Un bout de couloir ne donne au plus que la moitié de ce qui le sépare de chaque façade.
        S'il n'y a de lots que d'un côté (`seule`), ce côté prend tout."""
        if not bout or seule is not None:
            return [math.inf if seule == 0 else -math.inf if seule == 1 else self._milieu]
        haut, bas = min(min(t.a1, t.a2) for t in bout), max(max(t.b1, t.b2) for t in bout)
        c1, c2 = min(self._travers), max(self._travers)
        if not self._couloir:
            c1 = c2 = self._milieu
        debut, fin = (haut + c1) / 2, (c2 + bas) / 2
        pas = [round(k * PAS, 2) for k in range(math.ceil(debut / PAS), math.floor(fin / PAS) + 1)]
        return sorted([self._milieu, c1, c2, *pas], key=lambda v: abs(v - self._milieu))

    def mal_attribuee(self, rangees: Rangees) -> float:
        """Les mètres carrés que ces rangées ne répartissent pas selon leurs poids, sans rien
        régler : de quoi comparer deux façons de ranger les mêmes lots."""
        occupees = [i for i in (0, 1) if rangees[i]]
        seule = occupees[0] if len(occupees) == 1 else None
        _, avant, apres = self._parties
        try:
            limites = (self._limites(avant, seule)[0], self._limites(apres, seule)[0])
            #  Un côté sans lots perd sa surface : l'oublier rangerait tout du même côté.
            perdue = sum(
                t.aire
                for troncons, demandes in zip(self._troncons(limites), rangees)
                if not demandes
                for troncon in troncons
                for t in troncon
            )
            return self._repartir(limites, rangees)[0] + perdue
        except PlaceInsuffisante:
            return math.inf

    def decouper(self, rangees: Rangees) -> tuple[list[list[list[Point]]], ...]:
        """Par rangée, les polygones de chaque demande, dans l'ordre donné."""
        occupees = [i for i in (0, 1) if rangees[i]]
        seule = occupees[0] if len(occupees) == 1 else None
        _, avant, apres = self._parties
        choix = [self._limites(avant, seule), self._limites(apres, seule)]
        retenues = [choix[0][0], choix[1][0]]
        connus: dict[tuple[float, float], float] = {}

        def cout(limites: Sequence[float]) -> float:
            cle = (limites[0], limites[1])
            if cle not in connus:
                connus[cle] = self._repartir(cle, rangees)[0]
            return round(connus[cle] / GAIN_NEGLIGEABLE)

        #  Un bout, puis l'autre, tant qu'on y gagne : le coût ne fait que baisser.
        while True:
            depart = cout(retenues)
            for bout in (0, 1):
                essais = [[*retenues] for _ in choix[bout]]
                for essai, limite in zip(essais, choix[bout]):
                    essai[bout] = limite
                #  `min` garde le premier des ex aequo : le plus naturel.
                meilleur = min(essais, key=cout)
                if cout(meilleur) < cout(retenues):
                    retenues = meilleur
            if cout(retenues) >= depart:
                break
        _, repartition = self._repartir((retenues[0], retenues[1]), rangees)
        return tuple(
            [forme for troncon, cibles in cote for forme in self._trancher(troncon, cibles)]
            for cote in repartition
        )

    def _troncons(self, limites: tuple[float, float]) -> tuple[list[Troncon], list[Troncon]]:
        bords, *bouts = self._parties
        rangees = ([*bords[0]], [*bords[1]])
        for bout, limite in zip(bouts, limites):
            for t in bout:
                for rangee, morceaux in zip(rangees, t.partager(limite)):
                    rangee += [m for m in morceaux if m.hauteur >= MINCE]
        return tuple(_d_un_seul_tenant(r) for r in rangees)

    def _repartir(self, limites: tuple[float, float], rangees: Rangees):
        """(coût, par rangée : les tronçons occupés et la surface voulue de chaque lot).

        Le coût est la surface mal attribuée, en mètres carrés."""
        cotes = [
            (troncons, demandes)
            for troncons, demandes in zip(self._troncons(limites), rangees)
            if demandes
        ]
        surface = sum(t.aire for troncons, _ in cotes for troncon in troncons for t in troncon)
        surface += sum(d.dehors for _, demandes in cotes for d in demandes)
        poids = sum(d.poids for _, demandes in cotes for d in demandes)
        total, repartition = 0.0, []
        for troncons, demandes in cotes:
            #  Un grand balcon ne vide pas un logement : il lui reste au moins un quart.
            voulues = [
                max(d.poids / poids * surface - d.dehors, d.poids / poids * surface / 4)
                for d in demandes
            ]
            cout, groupes = _placer([sum(t.aire for t in tr) for tr in troncons], voulues)
            total += cout
            repartition.append([(tr, g) for tr, g in zip(troncons, groupes) if g])
        #  Une rangée sans lots garde sa place dans la réponse.
        for i in (0, 1):
            if not rangees[i]:
                repartition.insert(i, [])
        return total, repartition

    def _trancher(self, troncon: Troncon, voulues: list[float]) -> list[list[list[Point]]]:
        """Un tronçon, coupé en travers : une part par surface voulue, dans l'ordre."""
        aire_totale = sum(t.aire for t in troncon)
        debut, fin = troncon[0].debut, max(t.fin for t in troncon)
        angles = sorted({t.debut for t in troncon} | {t.fin for t in troncon})
        coupes = [debut]
        for cumul in list(accumulate(voulues))[:-1]:
            brute = _ou(troncon, aire_totale * cumul / sum(voulues))
            coupes.append(_poser(brute, angles))
        coupes.append(fin)
        parts = []
        for u1, u2 in zip(coupes, coupes[1:]):
            tranche = [m for t in troncon if (m := t.entre(u1, u2))]
            formes = [
                [(round(x, 2), round(y, 2)) for x, y in self._tourner(p)]
                for p in polygones(tranche)
            ]
            formes = [f for f in formes if abs(aire(f)) >= AIRE_MINIMALE]
            if not formes:
                raise PlaceInsuffisante
            parts.append(formes)
        return parts


def _d_un_seul_tenant(rangee: Troncon) -> list[Troncon]:
    """Une rangée, coupée là où l'on ne passe pas."""
    troncons: list[Troncon] = []
    precedentes: Troncon = []
    for debut in sorted({t.debut for t in rangee}):
        bande = [t for t in rangee if t.debut == debut]
        #  Une bande étroite entre une cage et un mur n'appartient à aucun lot.
        if max(t.hauteur for t in bande) < PASSAGE:
            precedentes = []
            continue
        if max((passage(a, b) for a in precedentes for b in bande), default=0.0) >= PASSAGE:
            troncons[-1] += bande
        else:
            troncons.append([*bande])
        precedentes = bande
    return troncons


def _placer(aires: list[float], voulues: list[float]) -> tuple[float, list[list[float]]]:
    """Quels lots dans quel tronçon, sans changer l'ordre, au plus près des surfaces voulues."""
    if not aires:
        raise PlaceInsuffisante
    cumuls = [0.0, *accumulate(voulues)]
    n = len(voulues)
    #  `meilleurs[j]` : (coût, coupures) des `j` premiers lots dans les tronçons déjà vus.
    meilleurs: list[Optional[tuple[float, tuple[int, ...]]]] = [(0.0, ()), *[None] * n]
    for rang, libre in enumerate(aires, start=1):
        suivants: list[Optional[tuple[float, tuple[int, ...]]]] = []
        for j in range(n + 1):
            #  Le dernier tronçon prend tout ce qui reste.
            if rang == len(aires) and j < n:
                suivants.append(None)
                continue
            essais = [
                (avant[0] + abs(libre - (cumuls[j] - cumuls[i])), (*avant[1], j))
                for i in range(j + 1)
                if (avant := meilleurs[i]) is not None
            ]
            suivants.append(min(essais) if essais else None)
        meilleurs = suivants
    fin = meilleurs[n]
    assert fin is not None
    cout, coupures = fin
    return cout, [voulues[i:j] for i, j in zip((0, *coupures), coupures)]


def _ou(troncon: Troncon, voulue: float) -> float:
    """L'abscisse avant laquelle le tronçon a exactement la surface voulue."""
    debut, fin = troncon[0].debut, max(t.fin for t in troncon)

    def avant(u: float) -> float:
        return sum(m.aire for t in troncon if (m := t.entre(debut, u)))

    return _dichotomie(avant, voulue, debut, fin)


def _dichotomie(croissante: Callable[[float], float], cible: float, a: float, b: float) -> float:
    while b - a > PRESQUE:
        milieu = (a + b) / 2
        a, b = (milieu, b) if croissante(milieu) < cible else (a, milieu)
    return (a + b) / 2


def _poser(u: float, angles: list[float]) -> float:
    """Sur l'angle de mur voisin, sinon sur la grille."""
    proche = min(angles, key=lambda a: abs(a - u))
    return proche if abs(proche - u) <= ATTRACTION + EPSILON else round(round(u / PAS) * PAS, 2)
