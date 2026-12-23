"""Situer la résidence : de l'adresse aux contours de ses bâtiments, par les données ouvertes (#3930).

Trois lectures, à la demande du gestionnaire du site, jamais à l'affichage :

1. le **géocodage** de l'adresse de la copropriété (Base adresse nationale, servie par la
   Géoplateforme de l'IGN) ;
2. les **parcelles** cadastrales autour du point trouvé (API Carto de l'IGN). Le point du
   géocodage tombe sur la chaussée, à quelques mètres de plusieurs parcelles : aucune règle
   ne désigne sûrement celle de la résidence (constaté le 23/12/2026, la plus proche était
   celle d'un voisin). Le gestionnaire du site CHOISIT ; la plus grande des proches est
   proposée ;
3. les **bâtiments** de la BD TOPO qui touchent les parcelles choisies (WFS de la
   Géoplateforme), dont on ne garde que ceux qui y tombent pour moitié au moins.

Les parcelles candidates se relisent à chaque étape, autour de la même adresse : le choix ne
voyage que par l'identifiant cadastral (`idu`), jamais par une géométrie reçue du client.

Sources sous Licence Ouverte 2.0 : la mention `SOURCE` figure sur le plan (spec, règle 2).
Jamais Google : ses conditions interdisent d'en extraire des contours.

## Ce qui part, ce qui revient

Part : l'adresse de la résidence, puis la géométrie de sa parcelle. Ni cookie ni clé, un
`User-Agent` générique. Revient : des géométries, lues strictement (`geo.anneau_exterieur`)
et bornées — aucune réponse n'est gardée telle quelle. Rien ne part de la démo publique.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from app.utils.demo import est_demo
from app.utils.plan import geo
from app.utils.plateforme import NOM_PLATEFORME

DELAI_S = 20

URL_GEOCODAGE = "https://data.geopf.fr/geocodage/search"
URL_PARCELLE = "https://apicarto.ign.fr/api/cadastre/parcelle"
URL_WFS = "https://data.geopf.fr/wfs/ows"
COUCHE_BATIMENTS = "BDTOPO_V3:batiment"

#: La mention des sources, servie avec le plan.
SOURCE = (
    "Sources : IGN — BD TOPO®, cadastre (API Carto), Base adresse nationale ; Licence Ouverte 2.0"
)


class SituationImpossible(Exception):
    """La résidence n'a pas pu être située. `raison` dit pourquoi ; le routeur en fait une
    phrase entière, que le catalogue des refus reconnaît (#3491)."""

    EN_DEMO = "en_demo"
    SANS_ADRESSE = "sans_adresse"
    INJOIGNABLE = "injoignable"
    ADRESSE_INCONNUE = "adresse_inconnue"
    SANS_PARCELLE = "sans_parcelle"
    SANS_BATIMENT = "sans_batiment"
    PARCELLE_INCONNUE = "parcelle_inconnue"

    def __init__(self, raison: str) -> None:
        super().__init__(raison)
        self.raison = raison


@dataclass
class Parcelle:
    idu: str
    section: str
    numero: str
    contenance: int
    #: La distance (mètres) du point de l'adresse à la parcelle — 0 s'il est dedans.
    distance: float
    #: L'anneau extérieur, en (lon, lat).
    anneau: list[geo.Point]


@dataclass
class Candidats:
    """Ce que le géocodage a compris, et les parcelles autour."""

    point: geo.Point
    adresse_lue: str
    parcelles: list[Parcelle]

    def proposees(self) -> list[str]:
        """La plus grande des parcelles proches du point : celle d'une copropriété, le plus souvent."""
        proches = [p for p in self.parcelles if p.distance <= geo.DISTANCE_PROPOSEE]
        return [max(proches, key=lambda p: p.contenance).idu] if proches else []


@dataclass
class Situation:
    """Ce que les sources ont rendu, en mètres autour de l'origine."""

    longitude: float
    latitude: float
    angle: float
    adresse_lue: str
    parcelles: list[list[geo.Point]]
    #: (référence IGN, contour en mètres)
    batiments: list[tuple[str, list[geo.Point]]] = field(default_factory=list)


def _entetes() -> dict:
    #  ⚠️ En ASCII : un en-tête HTTP n'admet pas d'accent.
    return {"User-Agent": f"{NOM_PLATEFORME} (plan-des-lots)"}


async def _lire(client, url: str, params: dict) -> dict:
    import httpx

    try:
        r = await client.get(url, params=params)
    except httpx.HTTPError as exc:
        raise SituationImpossible(SituationImpossible.INJOIGNABLE) from exc
    if r.status_code != 200:
        raise SituationImpossible(SituationImpossible.INJOIGNABLE)
    try:
        donnees = r.json()
    except ValueError as exc:
        raise SituationImpossible(SituationImpossible.INJOIGNABLE) from exc
    return donnees if isinstance(donnees, dict) else {}


def _objets(donnees: dict) -> list[dict]:
    objets = donnees.get("features")
    return [o for o in objets if isinstance(o, dict)] if isinstance(objets, list) else []


def _texte(valeur: object, longueur: int) -> str:
    return str(valeur or "")[:longueur]


async def _candidats(client, adresse: str) -> Candidats:
    if est_demo():
        raise SituationImpossible(SituationImpossible.EN_DEMO)  # rien ne part de la démo (#1902)
    if not adresse.strip():
        raise SituationImpossible(SituationImpossible.SANS_ADRESSE)
    trouve = _objets(await _lire(client, URL_GEOCODAGE, {"q": adresse, "limit": "1"}))
    coords = (trouve[0].get("geometry") or {}).get("coordinates") if trouve else None
    if not (
        isinstance(coords, list)
        and len(coords) >= 2
        and all(isinstance(v, (int, float)) for v in coords[:2])
    ):
        raise SituationImpossible(SituationImpossible.ADRESSE_INCONNUE)
    point = (float(coords[0]), float(coords[1]))
    libelle = _texte((trouve[0].get("properties") or {}).get("label"), 200)

    carre = {"type": "Polygon", "coordinates": [geo.carre_autour(point)]}
    parcelles: list[Parcelle] = []
    for o in _objets(await _lire(client, URL_PARCELLE, {"geom": json.dumps(carre)})):
        anneau = geo.anneau_exterieur(o.get("geometry"))
        prop = o.get("properties") or {}
        idu = _texte(prop.get("idu"), 20)
        if not anneau or not idu or any(p.idu == idu for p in parcelles):
            continue
        contenance = prop.get("contenance")
        parcelles.append(
            Parcelle(
                idu=idu,
                section=_texte(prop.get("section"), 4),
                numero=_texte(prop.get("numero"), 6),
                contenance=int(contenance) if isinstance(contenance, (int, float)) else 0,
                distance=round(geo.distance_au_polygone(point, anneau), 1),
                anneau=anneau,
            )
        )
    if not parcelles:
        raise SituationImpossible(SituationImpossible.SANS_PARCELLE)
    parcelles.sort(key=lambda p: (p.distance, -p.contenance))
    return Candidats(point=point, adresse_lue=libelle, parcelles=parcelles[: geo.MAX_CONTOURS])


async def candidats(adresse: str) -> Candidats:
    """Le point de l'adresse et les parcelles autour. Lève `SituationImpossible`."""
    import httpx

    async with httpx.AsyncClient(timeout=DELAI_S, headers=_entetes()) as client:
        return await _candidats(client, adresse)


async def situer(adresse: str, idus: list[str]) -> Situation:
    """Les bâtiments des parcelles choisies, en mètres. Lève `SituationImpossible`."""
    import httpx

    async with httpx.AsyncClient(timeout=DELAI_S, headers=_entetes()) as client:
        trouves = await _candidats(client, adresse)
        choisies = [p for p in trouves.parcelles if p.idu in set(idus)]
        if not choisies or len(choisies) != len(set(idus)):
            raise SituationImpossible(SituationImpossible.PARCELLE_INCONNUE)
        objets: list[tuple[dict, list[geo.Point]]] = []
        for p in choisies:
            params = {
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": COUCHE_BATIMENTS,
                "OUTPUTFORMAT": "application/json",
                "COUNT": str(geo.MAX_CONTOURS * 2),
                "CQL_FILTER": f"INTERSECTS(geometrie,{geo.polygone_wfs(p.anneau)})",
            }
            objets += [(o, p.anneau) for o in _objets(await _lire(client, URL_WFS, params))]

    origine = geo.centre([pt for p in choisies for pt in p.anneau])
    batiments: list[tuple[str, list[geo.Point]]] = []
    for o, anneau in objets:
        contour = geo.anneau_exterieur(o.get("geometry"))
        reference = _texte((o.get("properties") or {}).get("cleabs") or o.get("id"), 64)
        if (
            contour
            and geo.dans_la_parcelle(contour, anneau)
            and all(r != reference for r, _ in batiments)
        ):
            batiments.append((reference, geo.en_metres(contour, origine)))
    if not batiments:
        raise SituationImpossible(SituationImpossible.SANS_BATIMENT)
    parcelles_m = [geo.en_metres(p.anneau, origine) for p in choisies]
    adresse_m = geo.en_metres([trouves.point], origine)[0]
    return Situation(
        longitude=round(origine[0], 7),
        latitude=round(origine[1], 7),
        angle=geo.angle_de_la_rue(parcelles_m, adresse_m),
        adresse_lue=trouves.adresse_lue,
        parcelles=parcelles_m,
        batiments=batiments[: geo.MAX_CONTOURS],
    )
