"""PURE. Découper une surface en bandes, et refaire des zones de ces bandes (#3932).

Le découpage d'un étage a besoin de ce qui RESTE d'un contour quand on en ôte le couloir et les
cages. Comme `aires.aire_commune`, on balaie la surface : entre deux ordonnées où rien ne change,
ce qui reste n'est qu'une suite de trapèzes. Un trapèze se coupe et se mesure exactement.

Le repère est celui du balayage : `(en travers, le long)`. L'appelant y tourne ses points.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

from app.utils.plan.aires import EPSILON, Anneaux, cotes_de, croisements, intervalles
from app.utils.plan.geo import Point

#: Deux abscisses plus proches que cela n'en font qu'une (mètres) — loin sous le centimètre.
PRESQUE = 1e-6


@dataclass(frozen=True)
class Trapeze:
    """Une bande entre deux droites : de `a1` à `b1` au début, de `a2` à `b2` à la fin."""

    debut: float
    fin: float
    a1: float
    b1: float
    a2: float
    b2: float

    @property
    def aire(self) -> float:
        return (self.b1 - self.a1 + self.b2 - self.a2) / 2 * (self.fin - self.debut)

    @property
    def hauteur(self) -> float:
        """La plus grande des deux : une pointe de façade reste une bande."""
        return max(self.b1 - self.a1, self.b2 - self.a2)

    def bords(self, u: float) -> tuple[float, float]:
        t = (u - self.debut) / (self.fin - self.debut)
        return self.a1 + t * (self.a2 - self.a1), self.b1 + t * (self.b2 - self.b1)

    def entre(self, debut: float, fin: float) -> Trapeze | None:
        """Ce qui en reste entre deux abscisses."""
        debut, fin = max(debut, self.debut), min(fin, self.fin)
        if fin - debut < PRESQUE:
            return None
        return Trapeze(debut, fin, *self.bords(debut), *self.bords(fin))

    def partager(self, limite: float) -> tuple[list[Trapeze], list[Trapeze]]:
        """Ce qui est avant et après une droite tracée dans le sens du balayage."""
        coupes = {self.debut, self.fin}
        for v1, v2 in ((self.a1, self.a2), (self.b1, self.b2)):
            if min(v1, v2) < limite < max(v1, v2):
                coupes.add(self.debut + (limite - v1) / (v2 - v1) * (self.fin - self.debut))
        avant, apres = [], []
        for u1, u2 in zip(sorted(coupes), sorted(coupes)[1:]):
            morceau = self.entre(u1, u2)
            if morceau is None:
                continue
            a, b = morceau.bords((u1 + u2) / 2)
            if a < limite:
                avant.append(morceau._borne(min, limite))
            if b > limite:
                apres.append(morceau._borne(max, limite))
        return avant, apres

    def _borne(self, borne, limite: float) -> Trapeze:
        a1, b1, a2, b2 = (borne(v, limite) for v in (self.a1, self.b1, self.a2, self.b2))
        return Trapeze(self.debut, self.fin, a1, b1, a2, b2)


def _sans(pleins: list[Point], creux: list[Point]) -> list[Point]:
    """Des intervalles, moins d'autres. Une épaisseur nulle ne compte pas."""
    restes = []
    for debut, fin in pleins:
        for c1, c2 in creux:
            if c2 <= debut or c1 >= fin:
                continue
            restes.append((debut, c1))
            debut = c2
        restes.append((debut, fin))
    return [(a, b) for a, b in restes if b - a > PRESQUE]


def trapezes(pleins: Anneaux, creux: Anneaux = ()) -> list[Trapeze]:
    """Ce que la réunion des anneaux `pleins` a hors de celle des anneaux `creux`."""
    cotes = [c for anneau in (*pleins, *creux) for c in cotes_de(anneau)]
    #  Deux murs d'équerre se croisent à l'ordonnée de l'un d'eux, déjà connue.
    obliques = [c for c in cotes if c[0][0] != c[1][0] and c[0][1] != c[1][1]]
    ordonnees = sorted({y for (_, y), _ in cotes} | set(croisements(obliques, cotes)))
    sortie = []
    for u1, u2 in zip(ordonnees, ordonnees[1:]):
        if u2 - u1 < PRESQUE:
            continue
        #  Les bords sont des droites : lus au quart et aux trois quarts, ils se prolongent.
        quart = (u2 - u1) / 4
        premiers, seconds = (
            _sans(intervalles(pleins, u), intervalles(creux, u)) for u in (u1 + quart, u2 - quart)
        )
        if len(premiers) != len(seconds):
            premiers = seconds = _sans(
                intervalles(pleins, (u1 + u2) / 2), intervalles(creux, (u1 + u2) / 2)
            )
        for (a, b), (c, d) in zip(premiers, seconds):
            sortie.append(
                Trapeze(u1, u2, a - (c - a) / 2, b - (d - b) / 2, c + (c - a) / 2, d + (d - b) / 2)
            )
    return sortie


def passage(avant: Trapeze, apres: Trapeze) -> float:
    """La largeur par laquelle deux bandes qui se suivent communiquent ; nulle sinon."""
    if abs(avant.fin - apres.debut) > PRESQUE:
        return 0.0
    return max(0.0, min(avant.b2, apres.b1) - max(avant.a2, apres.a1))


def polygones(bandes: Iterable[Trapeze]) -> list[list[Point]]:
    """Les bandes, recousues en polygones simples. Ce qui entoure un trou en fait deux."""
    restantes = sorted(bandes, key=lambda t: (t.debut, t.a1))
    sortie = []
    while restantes:
        chaine = [restantes.pop(0)]
        while suites := [t for t in restantes if passage(chaine[-1], t) > PRESQUE]:
            suite = max(suites, key=lambda t: passage(chaine[-1], t))
            restantes.remove(suite)
            chaine.append(suite)
        aller = [p for t in chaine for p in ((t.a1, t.debut), (t.a2, t.fin))]
        retour = [p for t in reversed(chaine) for p in ((t.b2, t.fin), (t.b1, t.debut))]
        sortie.append(_sommets(aller + retour))
    return sortie


def _sommets(points: Sequence[Point]) -> list[Point]:
    """Sans les points répétés, ni ceux qui sont au milieu d'un mur droit."""
    uniques = [p for i, p in enumerate(points) if math.dist(p, points[i - 1]) > PRESQUE]
    n = len(uniques)
    return [
        p
        for i, p in enumerate(uniques)
        if abs(_virage(uniques[i - 1], p, uniques[(i + 1) % n])) > EPSILON
    ]


def _virage(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
