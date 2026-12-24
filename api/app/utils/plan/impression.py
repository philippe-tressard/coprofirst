"""Les plans des lots d'une personne, tracés pour un document imprimable (#4026).

L'écran trace un niveau dans `PlanNiveau.svelte` ; un PDF n'a pas de navigateur : le même niveau
se trace ici, en SVG, des mêmes données servies. Rien n'est relu ni recalculé du plan : ce module
reçoit des `NiveauDeMesLots`, donc des voisins DÉJÀ muets (`mes_niveaux`), et ne lit pas la base.

- Un sous-sol commun se montre par portion, une par bâtiment où la personne a un lot (#4019).
- Le dessin est calculé en POINTS, pas en mètres : un trait et un texte s'y mesurent comme sur le
  papier, là où l'écran s'appuie sur `vector-effect`, que WeasyPrint ne connaît pas.
- Divergence déclarée : le papier ne porte ni les signes (extincteurs, bacs de tri) ni l'échelle.
  Il situe un lot ; l'écran sert aussi à s'orienter dans les lieux.

🔴 Tout texte est ÉCHAPPÉ : les orientations et les noms viennent de l'administration.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from html import escape
from typing import Protocol

from app.utils.pdf_theme import FONT_SANS
from app.utils.plan import aires
from app.utils.plan.entrees import EntreePlan
from app.utils.plan.mes_niveaux import MON_LOT, NiveauDeMesLots
from app.utils.plan.niveaux import ZoneAuTrait

Texte = Callable[..., str]
Point = tuple[float, float]

#: La place du dessin sur la feuille, en points : la largeur utile d'un A4, et de quoi en mettre
#: deux par page.
LARGEUR, HAUTEUR = 520.0, 270.0
#: La bande où s'écrit une orientation (« Rue »), en points.
BANDE = 13.0
#: La plus grande taille d'un nom, en points : le mien se lit d'un coup d'œil. En dessous de la
#: plus petite, il ne s'imprimerait qu'en tache.
TAILLE_DU_MIEN, TAILLE, TAILLE_MIN = 17.0, 8.0, 3.5

ENCRE, DISCRET = "#1A1A2E", "#5A6070"
#: Fond et trait de chaque teinte qu'un niveau muet peut porter — les couleurs CLAIRES de
#: `#lib/plan/teintes.ts` ; l'or et le bleu sont ceux de la charte, que `recolorer` remplace.
_TEINTES = {
    MON_LOT: ("#C9983A", ENCRE),
    "autre_lot": ("#FFFFFF", "#B8C2D0"),
    "escalier": ("#E3E8EF", DISCRET),
    "ascenseur": ("#D0D8E4", DISCRET),
    "cage": ("#E3E8EF", DISCRET),
}
_COMMUNE = ("#F7F8FA", DISCRET)

CSS_PLANS = """.plan { break-inside: avoid; margin: 14pt 0 0; }
.plan .lieu { font-weight: 700; color: var(--navy); font-size: 11pt; margin: 0 0 4pt; }
.plan svg { display: block; }
.plan .legende { font-size: 8pt; margin: 3pt 0 0; }
.plan .legende span.case { display: inline-block; width: 7pt; height: 7pt; border: 1px solid;
  margin: 0 3pt 0 0; }
.plan .legende span.entree { margin-right: 10pt; }
"""


class LotNomme(Protocol):
    id: int
    nom_du_lot: str


def plans_des_lots(niveaux: Sequence[NiveauDeMesLots], lots: Iterable[LotNomme], t: Texte) -> str:
    """PURE. Sous le tableau des lots : ceux que personne n'a dessinés, puis un plan par niveau."""
    dessines = {i for n in niveaux for i in n.lots}
    restent = [escape(lot.nom_du_lot) for lot in lots if lot.id not in dessines]
    html = ""
    if restent:
        phrase = (
            t("Pas encore dessinés sur le plan : {lots}", lots=", ".join(restent))
            if len(restent) > 1
            else t("Pas encore dessiné sur le plan : {lots}", lots=restent[0])
        )
        html += f'<p class="note">{phrase}</p>'
    vues = [vue for n in niveaux for vue in _vues(n)]
    html += "".join(_plan(vue, t) for vue in vues)
    if vues:
        mention = t(
            "Plan indicatif, dessiné d'après les contours du cadastre et de la BD TOPO de l'IGN. "
            "Il situe les lots ; il ne vaut ni mesurage, ni titre."
        )
        html += f'<p class="note">{mention}</p>'
    return html


def _vues(niveau: NiveauDeMesLots) -> list[NiveauDeMesLots]:
    """Le niveau, ou une vue par bâtiment d'un sous-sol commun (`#lib/plan/portions.ts`)."""
    return [
        niveau.model_copy(update=p.model_dump(include={"batiment_id", "batiment", "cadre", "lots"}))
        for p in niveau.portions
    ] or [niveau]


def _plan(vue: NiveauDeMesLots, t: Texte) -> str:
    miens = {lot.id: lot.nom_du_lot for z in vue.zones for lot in z.lots if lot.id in set(vue.lots)}
    titre = escape(", ".join(miens.values()))
    partages = dict.fromkeys(
        lot.nom_du_lot for z in vue.zones if z.partagee for lot in z.lots if lot.id in miens
    )
    aide = ""
    if partages:
        phrase = t(
            "{lots} : la pièce dessinée réunit plusieurs lots, "
            "son emplacement exact n'y figure pas.",
            lots=escape(", ".join(partages)),
        )
        aide = f'<p class="note">{phrase}</p>'
    legende = "".join(
        f'<span class="entree"><span class="case" style="background:{fond};border-color:{trait}">'
        f"</span>{escape(e.libelle)}</span>"
        for e in vue.legende
        for fond, trait in (_TEINTES.get(e.teinte, _COMMUNE),)
    )
    return (
        f'<div class="plan"><h3>{titre}</h3>'
        f'<p class="lieu">{escape(vue.batiment)} · {escape(vue.libelle)}</p>{aide}'
        f'{_svg(vue)}<p class="legende">{legende}</p></div>'
    )


def _svg(vue: NiveauDeMesLots) -> str:
    x0, y0, largeur, hauteur = vue.cadre
    o = vue.orientations
    gauche, droite = (BANDE if cote else 0.0 for cote in (o.gauche, o.droite))
    haut, bas = (BANDE if cote else 0.0 for cote in (o.haut, o.bas))
    echelle = min((LARGEUR - gauche - droite) / largeur, (HAUTEUR - haut - bas) / hauteur)
    large, haute = largeur * echelle, hauteur * echelle
    total, dessous = gauche + large + droite, haut + haute + bas

    def pt(p: Point) -> Point:
        return gauche + (p[0] - x0) * echelle, haut + (p[1] - y0) * echelle

    def forme(points: Iterable[Point], attributs: str, nom: str = "polygon") -> str:
        trace = " ".join(f"{x:.2f},{y:.2f}" for x, y in map(pt, points))
        return f'<{nom} points="{trace}" stroke-linejoin="round" {attributs}/>'

    def dans_le_cadre(z: ZoneAuTrait) -> bool:
        xs, ys = zip(*z.points)
        return min(xs) < x0 + largeur and max(xs) > x0 and min(ys) < y0 + hauteur and max(ys) > y0

    zones = [z for z in vue.zones if dans_le_cadre(z)]
    miens = [z for z in zones if any(lot.id in vue.lots for lot in z.lots)]
    dessin = [forme(c, f'fill="none" stroke="{ENCRE}" stroke-width="1.6"') for c in vue.contours]
    for z in zones:
        fond, trait = _TEINTES.get(z.teinte, _COMMUNE)
        dessin.append(forme(z.points, f'fill="{fond}" stroke="{trait}" stroke-width="0.7"'))
    #  Les voisins, tracés après lui, mangeraient la moitié du contour d'un lot en valeur.
    dessin += [forme(z.points, f'fill="none" stroke="{ENCRE}" stroke-width="1.2"') for z in miens]
    dessin += [_nom(z, echelle, pt) for z in zones]
    dessin += [
        forme(s, 'fill="none" stroke="#C0392B" stroke-width="2.6"', "polyline")
        for z in miens
        for s in z.seuils
    ]
    dessin += [_entree(e, echelle, pt) for e in vue.entrees]
    cotes = [
        _texte(gauche + large / 2, BANDE / 2, TAILLE, o.haut, DISCRET),
        _texte(gauche + large / 2, dessous - BANDE / 2, TAILLE, o.bas, DISCRET),
        _texte(BANDE / 2, haut + haute / 2, TAILLE, o.gauche, DISCRET, tourne=-90),
        _texte(total - BANDE / 2, haut + haute / 2, TAILLE, o.droite, DISCRET, tourne=90),
    ]
    #  La portion d'un sous-sol coupe les zones de ses voisines : rien ne sort du cadre.
    coupe = f"cadre-{vue.id}-{vue.batiment_id or 0}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total:.2f} {dessous:.2f}" '
        f'width="{total:.2f}pt" height="{dessous:.2f}pt" font-family="{FONT_SANS}">'
        f'<defs><clipPath id="{coupe}"><rect x="{gauche:.2f}" y="{haut:.2f}" width="{large:.2f}" '
        f'height="{haute:.2f}"/></clipPath></defs>'
        f'<g clip-path="url(#{coupe})">{"".join(dessin)}</g>{"".join(cotes)}</svg>'
    )


def _texte(
    x: float,
    y: float,
    taille: float,
    texte: str,
    couleur: str = ENCRE,
    *,
    ancre: str = "middle",
    gras: bool = False,
    tourne: int = 0,
) -> str:
    """Un nom centré en hauteur sur `y` : la ligne de base se pose à la main, chaque moteur
    ayant son idée de `dominant-baseline`."""
    if not texte:
        return ""
    rotation = f' transform="rotate({tourne} {x:.2f} {y:.2f})"' if tourne else ""
    return (
        f'<text x="{x:.2f}" y="{y + taille * 0.35:.2f}" font-size="{taille:.2f}" fill="{couleur}" '
        f'font-weight="{700 if gras else 400}" text-anchor="{ancre}"{rotation}>{escape(texte)}</text>'
    )


def _nom(z: ZoneAuTrait, echelle: float, pt: Callable[[Point], Point]) -> str:
    """Le numéro de mon lot, en gros ; le nom d'une partie commune, tant qu'il reste lisible."""
    if not z.libelle:
        return ""
    libre, debout = aires.pose_du_libelle(z.points, z.libelle, z.centre)
    taille = min(TAILLE_DU_MIEN if z.lots else TAILLE, libre * echelle)
    if taille < TAILLE_MIN:
        return ""
    x, y = pt(z.centre)
    return _texte(x, y, taille, z.libelle, gras=bool(z.lots), tourne=-90 if debout else 0)


def _entree(e: EntreePlan, echelle: float, pt: Callable[[Point], Point]) -> str:
    """Par où l'on entre : une flèche vers la porte du hall, petite et grise aux autres niveaux."""
    (x1, y1), (x2, y2) = pt(e.depuis), pt(e.vers)
    longueur = math.dist((x1, y1), (x2, y2))
    if not longueur:
        return ""
    ux, uy = (x2 - x1) / longueur, (y2 - y1) / longueur
    couleur = "#1E3A5F" if e.a_ce_niveau else DISCRET
    trait, pointe = (0.18, 0.5) if e.a_ce_niveau else (0.06, 0.25)
    trait, pointe = trait * echelle, pointe * echelle
    debut = 0.0 if e.a_ce_niveau else longueur * 0.35
    col = longueur - pointe * 1.2
    profil = [
        (debut, -trait), (col, -trait), (col, -pointe), (longueur, 0),
        (col, pointe), (col, trait), (debut, trait),
    ]  # fmt: skip
    trace = " ".join(f"{x1 + ux * a - uy * b:.2f},{y1 + uy * a + ux * b:.2f}" for a, b in profil)
    #  Le nom reste droit : à droite d'une flèche verticale, au-dessus d'une flèche couchée.
    verticale = abs(uy) > abs(ux)
    x, y = (x1 + x2) / 2, (y1 + y2) / 2
    return f'<polygon points="{trace}" fill="{couleur}"/>' + _texte(
        x + (pointe + 3 if verticale else 0),
        y - (0 if verticale else pointe + TAILLE * 0.6),
        TAILLE if e.a_ce_niveau else TAILLE * 0.8,
        e.libelle,
        couleur,
        ancre="start" if verticale else "middle",
        gras=e.a_ce_niveau,
    )


__all__ = ["CSS_PLANS", "plans_des_lots"]
