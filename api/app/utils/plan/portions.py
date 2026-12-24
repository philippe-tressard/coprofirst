"""La portion d'un niveau commun qui concerne un bâtiment (#4019).

Un sous-sol d'un seul tenant court sous toute la résidence : montré en entier, une place y fait
quelques pixels et rien ne dit sous quel bâtiment elle est. Pour situer un lot, on en montre la
portion au droit de SON bâtiment — le contour de l'IGN le plus proche du lot, celui sous lequel
il est, ou devant lequel il est quand il est sous la cour.

Le cadre d'une portion est celui du bâtiment et de tous les lots qui s'y rattachent : le même
pour deux voisins. Le bâtiment vient du DESSIN, jamais de la fiche du lot : un parking n'y a pas
de bâtiment.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.copropriete import Batiment
from app.utils.batiments import libelle_batiment
from app.utils.plan import aires, geo

if TYPE_CHECKING:
    from app.utils.plan.niveaux import Points, ZonePlan


class Portion(BaseModel):
    batiment_id: int
    #: « Bât. 4 (A) ».
    batiment: str
    #: `[x, y, largeur, hauteur]`, en mètres, comme le cadre du niveau.
    cadre: tuple[float, float, float, float]
    #: Les lots de cette portion : c'est par eux qu'on la choisit.
    lots: list[int]


def _au_droit_de(centre, batis: list[tuple[int, "Points"]]) -> int:
    """Le bâtiment qui contient ce point, sinon le plus proche."""

    def ecart(contour) -> float:
        return 0.0 if geo.dedans(centre, contour) else aires.distance(centre, contour)

    return min(batis, key=lambda b: ecart(b[1]))[0]


def portions_du_niveau(
    session: Session,
    batis: list[tuple[int, "Points"]],
    zones: Iterable["ZonePlan"],
    marge: float,
    langue: str,
) -> list[Portion]:
    """Une portion par bâtiment au droit duquel un lot est dessiné. `batis` : dans le repère
    du niveau."""
    if not batis:
        return []
    siennes: dict[int, list["ZonePlan"]] = {}
    for zone in zones:
        if zone.lots:
            siennes.setdefault(_au_droit_de(zone.centre, batis), []).append(zone)
    noms = {
        b.id: libelle_batiment(b, langue=langue)
        for b in session.exec(select(Batiment).where(Batiment.id.in_(siennes))).all()
    }
    return [
        Portion(
            batiment_id=bati,
            batiment=noms[bati],
            cadre=aires.cadre_de(
                [c for b, c in batis if b == bati] + [z.points for z in lots], marge
            ),
            lots=sorted({lot.id for z in lots for lot in z.lots}),
        )
        for bati, lots in sorted(siennes.items())
    ]


__all__ = ["Portion", "portions_du_niveau"]
