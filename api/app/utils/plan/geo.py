"""PURE. La géométrie du plan des lots : des degrés aux mètres, et des mètres à l'écran (#3930).

Aucune dépendance géographique : à l'échelle d'une résidence (quelques centaines de
mètres), une projection plane autour de l'origine est juste au centimètre. Le repère
local a x vers l'est et y vers le nord ; l'écran a y vers le bas.

⚠️ Deux ordres d'axes circulent : le GeoJSON rend (longitude, latitude), et le filtre
spatial du WFS de l'IGN attend (latitude, longitude) — constaté le 23/12/2026, le filtre
dans l'autre ordre ne rendait rien. `polygone_wfs` est la seule à écrire ce filtre.
"""

from __future__ import annotations

import json
import math
from typing import Iterable, Sequence

Point = tuple[float, float]

#: Le rayon moyen de la Terre, en mètres.
RAYON_TERRE = 6_371_008.8
#: Bornes de ce qu'on accepte d'une source : au-delà, ce n'est plus une résidence.
MAX_POINTS = 2_000
MAX_CONTOURS = 40
#: La part des sommets d'un bâtiment qui doit tomber dans la parcelle : le filtre
#: `INTERSECTS` rend aussi les voisins qui la touchent.
PART_DANS_LA_PARCELLE = 0.5
#: Le demi-côté du carré où chercher la parcelle quand le point tombe sur la chaussée.
RAYON_RECHERCHE = 15.0
#: Une parcelle à moins de cette distance (mètres) du point de l'adresse peut être proposée.
DISTANCE_PROPOSEE = 10.0
#: La marge autour du dessin, en mètres.
MARGE = 2.0


def anneau_exterieur(geometrie: object) -> list[Point]:
    """L'anneau extérieur du plus grand polygone d'une géométrie GeoJSON, en (lon, lat).

    Lu strictement : tout ce qui n'est pas une liste de nombres est écarté, et une
    géométrie hors forme rend une liste vide plutôt qu'une exception.
    """
    if not isinstance(geometrie, dict):
        return []
    coords = geometrie.get("coordinates")
    genre = geometrie.get("type")
    if genre == "Polygon":
        polygones = [coords]
    elif genre == "MultiPolygon" and isinstance(coords, list):
        polygones = coords
    else:
        return []
    meilleur: list[Point] = []
    for polygone in polygones:
        if not isinstance(polygone, list) or not polygone:
            continue
        anneau = _points(polygone[0])
        if len(anneau) >= 3 and abs(aire(anneau)) > abs(aire(meilleur) if meilleur else 0):
            meilleur = anneau
    return meilleur


def points_de(texte: str) -> list:
    """La liste JSON d'une colonne de géométrie ; vide si elle est illisible."""
    try:
        valeur = json.loads(texte or "[]")
    except ValueError:
        return []
    return valeur if isinstance(valeur, list) else []


def _points(brut: object) -> list[Point]:
    if not isinstance(brut, list) or len(brut) > MAX_POINTS:
        return []
    sortie: list[Point] = []
    for p in brut:
        if (
            isinstance(p, list)
            and len(p) >= 2
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in p[:2])
        ):
            sortie.append((float(p[0]), float(p[1])))
    return sortie


def aire(points: Sequence[Point]) -> float:
    """L'aire signée (formule du lacet), dans l'unité des points."""
    n = len(points)
    return (
        sum(
            points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
            for i in range(n)
        )
        / 2
    )


def centre(points: Sequence[Point]) -> Point:
    """La moyenne des sommets — assez juste pour poser une origine ou un libellé."""
    sommets = sans_fermeture(points)
    n = len(sommets) or 1
    return (sum(p[0] for p in sommets) / n, sum(p[1] for p in sommets) / n)


def sans_fermeture(points: Sequence[Point]) -> list[Point]:
    pts = list(points)
    return pts[:-1] if len(pts) > 1 and pts[0] == pts[-1] else pts


def dedans(point: Point, polygone: Sequence[Point]) -> bool:
    """Le point est-il dans le polygone ? (lancer de rayon)"""
    x, y = point
    c = False
    pts = sans_fermeture(polygone)
    n = len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def dans_la_parcelle(contour: Sequence[Point], parcelle: Sequence[Point]) -> bool:
    """Le bâtiment appartient-il à la parcelle, et non à un voisin qui la touche ?"""
    sommets = sans_fermeture(contour)
    if not sommets:
        return False
    return sum(dedans(p, parcelle) for p in sommets) >= len(sommets) * PART_DANS_LA_PARCELLE


def en_metres(points: Iterable[Point], origine: Point) -> list[Point]:
    """(lon, lat) → (x est, y nord) en mètres autour de l'origine, au centimètre."""
    lon0, lat0 = origine
    k = math.pi / 180 * RAYON_TERRE
    c = math.cos(math.radians(lat0))
    return [(round((lon - lon0) * k * c, 2), round((lat - lat0) * k, 2)) for lon, lat in points]


def carre_autour(point: Point, rayon: float = RAYON_RECHERCHE) -> list[list[float]]:
    """Un carré de `rayon` mètres de demi-côté autour d'un point (lon, lat), fermé."""
    lon, lat = point
    dlat = rayon / (math.pi / 180 * RAYON_TERRE)
    dlon = dlat / math.cos(math.radians(lat))
    coins = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
    return [[lon + i * dlon, lat + j * dlat] for i, j in coins]


def distance_au_polygone(point: Point, polygone: Sequence[Point]) -> float:
    """La distance (mètres) d'un point (lon, lat) au polygone (lon, lat) — 0 s'il est dedans."""
    if dedans(point, polygone):
        return 0.0
    pts = sans_fermeture(en_metres(polygone, point))
    if not pts:
        return math.inf
    return min(
        distance_au_segment((0.0, 0.0), pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))
    )


def polygone_wfs(points: Sequence[Point]) -> str:
    """Le polygone (lon, lat) écrit pour le filtre `INTERSECTS` du WFS : latitude d'abord."""
    pts = list(points)
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return "POLYGON((" + ",".join(f"{lat:.8f} {lon:.8f}" for lon, lat in pts) + "))"


def angle_de_la_rue(parcelles_m: Sequence[Sequence[Point]], adresse_m: Point) -> float:
    """L'angle (degrés) qui met à l'horizontale le côté de parcelle le plus proche de
    l'adresse — la façade sur rue, le plus souvent. Ramené dans ]-90, 90] : le nord reste
    plutôt en haut ; le gestionnaire du site tourne d'un quart de tour s'il le faut."""
    meilleur, distance = None, math.inf
    for parcelle in parcelles_m:
        pts = sans_fermeture(parcelle)
        for i in range(len(pts) if len(pts) >= 2 else 0):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            d = distance_au_segment(adresse_m, a, b)
            if d < distance:
                meilleur, distance = (a, b), d
    if meilleur is None:
        return 0.0
    (x1, y1), (x2, y2) = meilleur
    a = normaliser_angle(math.degrees(math.atan2(y2 - y1, x2 - x1)))
    if a <= -90:
        a += 180
    elif a > 90:
        a -= 180
    return round(a, 1)


def normaliser_angle(angle: float) -> float:
    """Un angle ramené dans ]-180, 180], au dixième de degré."""
    a = math.fmod(angle, 360.0)
    if a <= -180:
        a += 360
    elif a > 180:
        a -= 360
    return round(a, 1)


def distance_au_segment(p: Point, a: Point, b: Point) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    longueur2 = dx * dx + dy * dy
    t = 0.0 if longueur2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / longueur2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def a_l_ecran(points: Sequence[Point], angle: float) -> list[Point]:
    """Tourne de `-angle` (la rue à l'horizontale) et retourne y pour l'écran (y vers le bas).

    Une rotation suivie du changement de sens de y : le plan n'est pas mis en miroir, il
    se lit comme une carte dont le haut serait tourné de `angle`."""
    t = math.radians(-angle)
    c, s = math.cos(t), math.sin(t)
    return [(x * c - y * s, -(x * s + y * c)) for x, y in points]


def cadrer(formes: Sequence[Sequence[Point]]) -> tuple[list[list[Point]], float, float]:
    """Décale les formes pour que le dessin commence à la marge : (formes, largeur, hauteur)."""
    tous = [p for f in formes for p in f]
    if not tous:
        return [list(f) for f in formes], 0.0, 0.0
    x0 = min(p[0] for p in tous) - MARGE
    y0 = min(p[1] for p in tous) - MARGE
    largeur = max(p[0] for p in tous) - x0 + MARGE
    hauteur = max(p[1] for p in tous) - y0 + MARGE
    decalees = [[(round(x - x0, 2), round(y - y0, 2)) for x, y in f] for f in formes]
    return decalees, round(largeur, 2), round(hauteur, 2)
