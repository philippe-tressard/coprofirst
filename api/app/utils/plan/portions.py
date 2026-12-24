"""La portion d'un niveau commun qui concerne un bâtiment (#4019).

Un sous-sol d'un seul tenant court sous toute la résidence : montré en entier, une place y fait
quelques pixels et rien ne dit de quel bâtiment elle relève. Pour situer un lot, on en montre la
portion de SON bâtiment — celui dont la circulation le DESSERT (`Lot.circulation_perimetre_id`),
par où l'on y descend. Un parking n'a pas de bâtiment sur sa fiche ; il a une desserte.

🔴 Pas le bâtiment dont le contour est au-dessus. Les contours de l'IGN ne sont pas forcément
calés sur le dessin du sous-sol, et deux bâtiments se touchent : des places que l'ascenseur du 4
dessert se seraient montrées sous le 3, sans leur cage ni leur rampe.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Mapping, Optional, Sequence

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.copropriete import Batiment
from app.utils.batiments import libelle_batiment
from app.utils.perimetres import arbre, batiments_cibles
from app.utils.plan import aires

if TYPE_CHECKING:
    from app.utils.plan.niveaux import ZonePlan


class Portion(BaseModel):
    batiment_id: int
    #: « Bât. 4 (A) ».
    batiment: str
    #: `[x, y, largeur, hauteur]`, en mètres, comme le cadre du niveau.
    cadre: tuple[float, float, float, float]
    #: Les lots de cette portion : c'est par eux qu'on la choisit.
    lots: list[int]


def _batiment_par_noeud(noeuds: set[int]) -> dict[int, int]:
    """« Bât. 4 › Ascenseur » → le bâtiment 4. Un nœud d'aucun bâtiment, ou de plusieurs, manque."""
    codes = {n.id: n.code for n in arbre().values() if n.id in noeuds}
    cibles = {ident: batiments_cibles([code]) for ident, code in codes.items()}
    return {ident: min(batis) for ident, batis in cibles.items() if len(batis) == 1}


def portions_du_niveau(
    session: Session,
    zones: Sequence["ZonePlan"],
    dessertes: Mapping[int, Optional[int]],
    marge: float,
    langue: str,
) -> list[Portion]:
    """Une portion par bâtiment qui dessert un lot du niveau. `dessertes` : lot → nœud.

    Son cadre va de ses lots et de ses cages à ce qui les entoure : un local, une rampe, un lot
    sans desserte suivent le repère le plus proche. Le couloir qui court d'un bâtiment à l'autre
    n'est d'aucun : il élargirait chaque portion au niveau entier. Sans desserte connue, aucune
    portion : le niveau se montre en entier."""
    noeuds = {z.circulation_perimetre_id for z in zones} | set(dessertes.values())
    batiment_de = _batiment_par_noeud(noeuds - {None})

    lots: dict[int, set[int]] = {}
    formes: dict[int, list] = {}
    reperes: list[tuple[tuple[float, float], int]] = []
    restes = []
    for zone in zones:
        siens = {lot.id: batiment_de.get(dessertes.get(lot.id)) for lot in zone.lots}
        batis = {b for b in siens.values() if b is not None}
        if zone.circulation_perimetre_id in batiment_de:
            batis.add(batiment_de[zone.circulation_perimetre_id])
        for bati in batis:
            formes.setdefault(bati, []).append(zone.points)
            reperes.append((zone.centre, bati))
        for lot, bati in siens.items():
            if bati is not None:
                lots.setdefault(bati, set()).add(lot)
        if not batis or None in siens.values():
            restes.append((zone, [lot for lot, bati in siens.items() if bati is None]))
    if not reperes:
        return []

    def le_plus_proche(point) -> int:
        return min(reperes, key=lambda r: math.dist(point, r[0]))[1]

    for zone, sans_desserte in restes:
        if sans_desserte:
            bati = le_plus_proche(zone.centre)
            lots.setdefault(bati, set()).update(sans_desserte)
            formes.setdefault(bati, []).append(zone.points)
        elif len(autour := {le_plus_proche(p) for p in zone.points}) == 1:
            formes.setdefault(autour.pop(), []).append(zone.points)

    noms = {
        b.id: libelle_batiment(b, langue=langue)
        for b in session.exec(select(Batiment).where(Batiment.id.in_(lots))).all()
    }
    return [
        Portion(
            batiment_id=bati,
            batiment=noms[bati],
            cadre=aires.cadre_de(formes[bati], marge),
            lots=sorted(siens),
        )
        for bati, siens in sorted(lots.items())
        if bati in noms
    ]


__all__ = ["Portion", "portions_du_niveau"]
