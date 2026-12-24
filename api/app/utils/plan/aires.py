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
from typing import Iterable, Sequence

from app.utils.plan.geo import Point, a_l_ecran, dedans, distance_au_segment

Anneaux = Sequence[Sequence[Point]]

#: Deux ordonnées plus proches que cela n'en font qu'une.
EPSILON = 1e-9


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
        for (x1, y1), (x2, y2) in cotes_de(contour):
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


def cotes_de(contour: Sequence[Point]) -> list[tuple[Point, Point]]:
    n = len(contour)
    return [(contour[i], contour[(i + 1) % n]) for i in range(n)] if n >= 2 else []


def croisements(a: list[tuple[Point, Point]], b: list[tuple[Point, Point]]) -> list[float]:
    """Les ordonnées où un côté de `a` croise un côté de `b`."""
    sortie = []
    for (x1, y1), (x2, y2) in a:
        for (x3, y3), (x4, y4) in b:
            d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
            if abs(d) < EPSILON:
                continue
            t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
            u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
            if 0 <= t <= 1 and 0 <= u <= 1:
                sortie.append(y1 + t * (y2 - y1))
    return sortie


def intervalles(anneaux: Anneaux, y: float) -> list[tuple[float, float]]:
    """Ce que l'horizontale `y` traverse de la RÉUNION des anneaux, intervalles disjoints."""
    bruts: list[tuple[float, float]] = []
    for anneau in anneaux:
        xs = sorted(
            x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            for (x1, y1), (x2, y2) in cotes_de(anneau)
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


def cadre_de(formes: Anneaux, marge: float) -> tuple[float, float, float, float]:
    """`[x, y, largeur, hauteur]` : le rectangle qui contient ces formes, et sa marge."""
    x0, y0, x1, y1 = _boite(formes) if any(formes) else (0.0, 0.0, 10.0, 10.0)
    return (
        round(x0 - marge, 2),
        round(y0 - marge, 2),
        round(x1 - x0 + 2 * marge, 2),
        round(y1 - y0 + 2 * marge, 2),
    )


def aire_commune(a: Anneaux, b: Anneaux) -> float:
    """L'aire que la réunion des anneaux `a` partage avec celle des anneaux `b`."""
    if not any(a) or not any(b):
        return 0.0
    ax1, ay1, ax2, ay2 = _boite(a)
    bx1, by1, bx2, by2 = _boite(b)
    haut, bas = max(ay1, by1), min(ay2, by2)
    if haut >= bas or max(ax1, bx1) >= min(ax2, bx2):
        return 0.0
    cotes = (
        [c for anneau in a for c in cotes_de(anneau)],
        [c for anneau in b for c in cotes_de(anneau)],
    )
    #  Deux anneaux d'un même côté se croisent aussi : leur réunion change là.
    tous = cotes[0] + cotes[1]
    ordonnees = sorted(
        {y for (_, y), _ in tous if haut < y < bas}
        | {y for y in croisements(tous, tous) if haut < y < bas}
        | {haut, bas}
    )
    total = 0.0
    for y1, y2 in zip(ordonnees, ordonnees[1:]):
        if y2 - y1 < EPSILON:
            continue
        milieu = (y1 + y2) / 2
        largeur = sum(
            max(0.0, min(f1, f2) - max(d1, d2))
            for d1, f1 in intervalles(a, milieu)
            for d2, f2 in intervalles(b, milieu)
        )
        total += largeur * (y2 - y1)
    return total


def point_interieur(points: Sequence[Point], texte: str = "") -> Point:
    """Où poser le nom d'une zone : là où il s'écrit le plus gros sans en sortir (#3979).

    La plus grande LARGEUR ne suffit pas : le pied d'un « L » est souvent une bande basse. Entre
    des places qui se valent à un dixième près, la plus proche du centre de la zone. L'éditeur du
    site suit la même règle pour une forme pas encore enregistrée (`front/src/lib/plan/trace.ts`)."""
    masse = _centre_de_masse(points)
    places = [(taille_du_libelle(points, texte, c), c) for c in _places_possibles(points, masse)]
    seuil = max((t for t, _ in places), default=0.0) * 0.9
    if not seuil:
        return points[0]
    #  Deux branches jumelles sont à la même distance : la plus haute, puis celle de gauche.
    x, y = min(
        (c for t, c in places if t >= seuil),
        key=lambda c: (round(math.dist(c, masse), 2), round(c[1], 2), c[0]),
    )
    return (round(x, 2), round(y, 2))


#: Un nom ne passe debout que s'il s'y écrit nettement plus gros.
_AVANTAGE_DEBOUT = 1.4


def taille_du_libelle(points: Sequence[Point], texte: str, centre: Point) -> float:
    """La taille à laquelle `texte`, centré là, touche le bord de la zone — nulle hors d'elle.

    Couché, ou debout s'il y gagne assez : sa taille y est alors ramenée à celle d'un nom couché."""
    couche, debout = _tailles_possibles(points, texte, centre)
    return max(couche, debout / _AVANTAGE_DEBOUT)


def pose_du_libelle(points: Sequence[Point], texte: str, centre: Point) -> tuple[float, bool]:
    """La taille à laquelle l'écrire, et s'il se lit mieux debout — ce que l'écran calcule de son
    côté (`trace.ts`, `tailleLibelle`), pour qui trace sans lui (`impression`)."""
    couche, debout = _tailles_possibles(points, texte, centre)
    return (debout, True) if debout > couche * _AVANTAGE_DEBOUT else (couche, False)


def _tailles_possibles(points: Sequence[Point], texte: str, centre: Point) -> tuple[float, float]:
    """Couché, puis debout."""
    if not dedans(centre, points):
        return 0.0, 0.0
    #  Pour une taille de 1 : une lettre fait 0,72 de large, et le nom garde un peu d'air autour.
    longueur, hauteur = max(2, len(texte)) * 0.72 / 0.85, 1 / 0.6
    couche = _demi_boite_libre(points, centre, longueur / 2, hauteur / 2)
    debout = _demi_boite_libre(points, centre, hauteur / 2, longueur / 2)
    return couche, debout


def _demi_boite_libre(points: Sequence[Point], centre: Point, lx: float, ly: float) -> float:
    """Combien de fois la boîte de demi-côtés `lx`, `ly` grandit avant de toucher un mur."""
    cx, cy = centre
    libre = math.inf
    for (x1, y1), (x2, y2) in cotes_de(points):
        ax, ay = (x1 - cx) / lx, (y1 - cy) / ly
        dx, dy = (x2 - x1) / lx, (y2 - y1) / ly
        #  L'écart est convexe le long du mur : son minimum est à un bout ou à une cassure.
        cassures = ((-ax, dx), (-ay, dy), (ay - ax, dx - dy), (-ax - ay, dx + dy))
        for t in (0.0, 1.0, *(n / d for n, d in cassures if abs(d) > EPSILON)):
            if 0 <= t <= 1:
                libre = min(libre, max(abs(ax + t * dx), abs(ay + t * dy)))
    return libre


def _places_possibles(points: Sequence[Point], masse: Point) -> set[Point]:
    """Le centre, et le milieu de chaque traversée entre deux sommets, recentré dans sa pièce."""
    couches = [[(y, x) for x, y in points]]

    def milieu(anneaux: Anneaux, en: float, contenant: float) -> float:
        for debut, fin in intervalles(anneaux, en):
            if debut <= contenant <= fin:
                return (debut + fin) / 2
        return contenant

    places = {masse}
    for y in _entre_deux(p[1] for p in points):
        places |= {((a + b) / 2, y) for a, b in intervalles([points], y)}
    for x in _entre_deux(p[0] for p in points):
        places |= {(x, (a + b) / 2) for a, b in intervalles(couches, x)}
    for x, y in list(places):
        for _ in range(2):
            y = milieu(couches, x, y)
            places.add((x, y))
            x = milieu([points], y, x)
            places.add((x, y))
    return places


def _entre_deux(valeurs: Iterable[float]) -> list[float]:
    rangees = sorted(set(valeurs))
    return [(a + b) / 2 for a, b in zip(rangees, rangees[1:])]


def _centre_de_masse(points: Sequence[Point]) -> Point:
    double = sx = sy = 0.0
    for (x1, y1), (x2, y2) in cotes_de(points):
        croix = x1 * y2 - x2 * y1
        double += croix
        sx += (x1 + x2) * croix
        sy += (y1 + y2) * croix
    return (sx / (3 * double), sy / (3 * double)) if abs(double) > EPSILON else points[0]


def distance(point: Point, points: Sequence[Point]) -> float:
    """La distance d'un point au plus proche sommet ou côté d'un polygone, au même repère."""
    return min((distance_au_segment(point, a, b) for a, b in cotes_de(points)), default=math.inf)


def _sens_du_mur(point: Point, points: Sequence[Point]) -> Point:
    """Le vecteur unitaire du mur le plus proche d'un point ; nul si la zone n'a pas de mur."""
    cotes = [c for c in cotes_de(points) if c[0] != c[1]]
    if not cotes:
        return (0.0, 0.0)
    (x1, y1), (x2, y2) = min(cotes, key=lambda c: distance_au_segment(point, *c))
    longueur = math.hypot(x2 - x1, y2 - y1)
    return ((x2 - x1) / longueur, (y2 - y1) / longueur)


def fleche_vers(porte: Point, points: Sequence[Point], longueur: float) -> list[Point]:
    """`[dehors, porte]` : ce qui arrive droit sur la porte d'une zone, de l'autre côté du mur."""
    u, v = _sens_du_mur(porte, points)
    x, y = porte
    #  À cinq centimètres du mur : dedans, c'est l'autre côté qui donne dehors.
    if dedans((x - v * 0.05, y + u * 0.05), points):
        u, v = -u, -v
    return [
        (round(x - v * longueur, 2), round(y + u * longueur, 2)),
        (round(x, 2), round(y, 2)),
    ]


def seuil_de_porte(point: Point, points: Sequence[Point], largeur: float) -> list[Point]:
    """Le segment à tracer pour une porte : `largeur` mètres, le long du mur le plus proche."""
    u, v = _sens_du_mur(point, points)
    dx, dy = u * largeur / 2, v * largeur / 2
    x, y = point
    return [(round(x - dx, 2), round(y - dy, 2)), (round(x + dx, 2), round(y + dy, 2))]
