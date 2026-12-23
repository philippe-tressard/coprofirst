"""PURE. Les aires et les repères des niveaux du plan (#3931).

Deux besoins que `geo` n'a pas :

- **comparer deux niveaux** : chacun a son repère, dans l'axe de ses murs (`models/plan`).
  `vers_residence` et `vers_niveau` passent de l'un à celui de la résidence ;
- **mesurer ce que deux zones ont en commun**, quelle que soit leur forme (une découpe rend un
  polygone creux), sans bibliothèque géographique. `aire_commune` balaie de haut en bas : entre
  deux ordonnées où rien ne change (ni sommet, ni croisement de côtés), chaque polygone n'est
  qu'une suite de trapèzes, et la largeur commune varie en ligne droite. Son milieu fois la
  hauteur de la bande est donc exact, pas une approximation.
"""

from __future__ import annotations

import math
from typing import Sequence

from app.utils.plan.geo import Point, a_l_ecran, distance_au_segment

Anneaux = Sequence[Sequence[Point]]

#: Deux ordonnées plus proches que cela n'en font qu'une.
_EPSILON = 1e-9


def vers_niveau(points: Sequence[Point], origine: Point, angle: float) -> list[tuple[float, float]]:
    """Du repère de la résidence à celui d'un niveau (x à droite, y en bas), au centimètre."""
    ox, oy = origine
    return [
        (round(x, 2), round(y, 2))
        for x, y in a_l_ecran([(x - ox, y - oy) for x, y in points], angle)
    ]


def vers_residence(
    points: Sequence[Point], origine: Point, angle: float
) -> list[tuple[float, float]]:
    """L'inverse de `vers_niveau`, sans arrondi : il ne sert qu'à comparer ou à changer de repère."""
    ox, oy = origine
    t = math.radians(angle)
    c, s = math.cos(t), math.sin(t)
    return [(ox + u * c + v * s, oy + u * s - v * c) for u, v in points]


def axe_des_murs(contours: Anneaux, reference: float) -> float:
    """La direction (degrés) que suit la plus grande longueur de murs, à un quart de tour près :
    des quatre possibles, celle qui est la plus proche de `reference` — l'angle du plan de la
    résidence, pour que le niveau se lise dans le même sens que lui."""
    longueurs: dict[float, float] = {}
    for contour in contours:
        for (x1, y1), (x2, y2) in _cotes(contour):
            longueur = math.hypot(x2 - x1, y2 - y1)
            if longueur:
                direction = round(math.degrees(math.atan2(y2 - y1, x2 - x1)) % 90, 1) % 90
                longueurs[direction] = longueurs.get(direction, 0.0) + longueur
    if not longueurs:
        return reference
    #  Un mur relevé à un degré près compte avec ses voisins.
    axe = max(
        longueurs,
        key=lambda d: sum(n for autre, n in longueurs.items() if _ecart(d, autre) <= 1.0),
    )
    quarts = round((reference - axe) / 90)
    return round(axe + 90 * quarts, 1)


def _ecart(a: float, b: float) -> float:
    d = abs(a - b) % 90
    return min(d, 90 - d)


def _cotes(contour: Sequence[Point]) -> list[tuple[Point, Point]]:
    n = len(contour)
    return [(contour[i], contour[(i + 1) % n]) for i in range(n)] if n >= 2 else []


def _croisements(a: list[tuple[Point, Point]], b: list[tuple[Point, Point]]) -> list[float]:
    """Les ordonnées où un côté de `a` croise un côté de `b`."""
    sortie = []
    for (x1, y1), (x2, y2) in a:
        for (x3, y3), (x4, y4) in b:
            d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
            if abs(d) < _EPSILON:
                continue
            t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
            u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
            if 0 <= t <= 1 and 0 <= u <= 1:
                sortie.append(y1 + t * (y2 - y1))
    return sortie


def _intervalles(anneaux: Anneaux, y: float) -> list[tuple[float, float]]:
    """Ce que l'horizontale `y` traverse de la RÉUNION des anneaux, intervalles disjoints."""
    bruts: list[tuple[float, float]] = []
    for anneau in anneaux:
        xs = sorted(
            x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            for (x1, y1), (x2, y2) in _cotes(anneau)
            if (y1 > y) != (y2 > y)
        )
        bruts += list(zip(xs[::2], xs[1::2]))
    fusionnes: list[tuple[float, float]] = []
    for debut, fin in sorted(bruts):
        if fusionnes and debut <= fusionnes[-1][1]:
            fusionnes[-1] = (fusionnes[-1][0], max(fin, fusionnes[-1][1]))
        else:
            fusionnes.append((debut, fin))
    return fusionnes


def _boite(anneaux: Anneaux) -> tuple[float, float, float, float]:
    xs = [p[0] for a in anneaux for p in a]
    ys = [p[1] for a in anneaux for p in a]
    return min(xs), min(ys), max(xs), max(ys)


def aire_commune(a: Anneaux, b: Anneaux) -> float:
    """L'aire que la réunion des anneaux `a` partage avec celle des anneaux `b`."""
    if not any(a) or not any(b):
        return 0.0
    ax1, ay1, ax2, ay2 = _boite(a)
    bx1, by1, bx2, by2 = _boite(b)
    haut, bas = max(ay1, by1), min(ay2, by2)
    if haut >= bas or max(ax1, bx1) >= min(ax2, bx2):
        return 0.0
    cotes = [c for anneau in a for c in _cotes(anneau)], [c for anneau in b for c in _cotes(anneau)]
    #  Deux anneaux d'un même côté se croisent aussi : leur réunion change là.
    tous = cotes[0] + cotes[1]
    ordonnees = sorted(
        {y for (_, y), _ in tous if haut < y < bas}
        | {y for y in _croisements(tous, tous) if haut < y < bas}
        | {haut, bas}
    )
    total = 0.0
    for y1, y2 in zip(ordonnees, ordonnees[1:]):
        if y2 - y1 < _EPSILON:
            continue
        milieu = (y1 + y2) / 2
        largeur = sum(
            max(0.0, min(f1, f2) - max(d1, d2))
            for d1, f1 in _intervalles(a, milieu)
            for d2, f2 in _intervalles(b, milieu)
        )
        total += largeur * (y2 - y1)
    return total


def point_interieur(points: Sequence[Point]) -> Point:
    """Où poser le libellé d'une zone : au milieu de sa plus grande largeur, là où il tient.

    La moyenne des sommets d'un « L » tombe dehors ; ici, le point est toujours dedans."""
    ys = sorted({y for _, y in points})
    meilleur, largeur = points[0], 0.0
    milieu_h = (ys[0] + ys[-1]) / 2
    #  Entre deux largeurs égales, la bande la plus proche du milieu de la hauteur.
    bandes = sorted(((y1 + y2) / 2 for y1, y2 in zip(ys, ys[1:])), key=lambda y: abs(y - milieu_h))
    for y in bandes:
        for debut, fin in _intervalles([points], y):
            if fin - debut > largeur + _EPSILON:
                meilleur, largeur = ((debut + fin) / 2, y), fin - debut
    return (round(meilleur[0], 2), round(meilleur[1], 2))


def distance(point: Point, points: Sequence[Point]) -> float:
    """La distance d'un point au plus proche sommet ou côté d'un polygone, au même repère."""
    return min((distance_au_segment(point, a, b) for a, b in _cotes(points)), default=math.inf)


def seuil_de_porte(point: Point, points: Sequence[Point], largeur: float) -> list[Point]:
    """Le segment à tracer pour une porte : `largeur` mètres, le long du mur le plus proche."""
    cotes = [c for c in _cotes(points) if c[0] != c[1]]
    if not cotes:
        return [point, point]
    (x1, y1), (x2, y2) = min(cotes, key=lambda c: distance_au_segment(point, *c))
    longueur = math.hypot(x2 - x1, y2 - y1)
    dx, dy = (x2 - x1) / longueur * largeur / 2, (y2 - y1) / longueur * largeur / 2
    x, y = point
    return [(round(x - dx, 2), round(y - dy, 2)), (round(x + dx, 2), round(y + dy, 2))]
