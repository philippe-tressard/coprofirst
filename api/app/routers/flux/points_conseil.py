"""Flux — rubrique Point CS / Syndic : un compte rendu validé (#2042).

UNE entrée par point validé — jamais une par affaire : arbitré le 17/10/2026,
pour qu'une réunion de vingt affaires ne noie pas le fil. Elle paraît à la
VALIDATION (`valide_le`) et ne se lit que du conseil syndical et des comptes du
syndic (`lit_les_points_conseil`) ; elle mène au Reporting, que le conseil seul
ouvre — le syndic lit la carte, sans lien.
"""

from sqlmodel import col, select

from app.models.points_conseil import VALIDE, PointConseil
from app.auth.deps import est_moderateur
from app.utils.dates_fr import date_longue
from app.utils.liens import lien_element
from app.utils.messages_api import formuler, formuler_selon_nombre
from app.utils.lecteurs_du_conseil import lit_les_points_conseil
from app.utils.points_conseil import nombres_abordees

from .commun import ContexteFlux
from .schemas import FluxItem


def titre_point(debut, langue: str) -> str:
    """« Point CS / Syndic du 3 décembre 2026 », dans la langue du lecteur (#3392)."""
    return formuler("Point CS / Syndic du {date}", langue, date=date_longue(debut, langue))


def detail_point(n: int, langue: str) -> str:
    """« Compte rendu validé — 2 affaires abordées. », accordé selon la langue."""
    return formuler_selon_nombre(
        "Compte rendu validé — {n} affaire abordée.",
        "Compte rendu validé — {n} affaires abordées.",
        n,
        langue,
    )


def collecter(ctx: ContexteFlux) -> list[FluxItem]:
    if not lit_les_points_conseil(ctx.user):
        return []
    points = ctx.session.exec(
        select(PointConseil)
        .where(PointConseil.etat == VALIDE, col(PointConseil.valide_le) >= ctx.since)
        .order_by(col(PointConseil.valide_le).desc())
    ).all()
    lien = est_moderateur(ctx.user)
    #  Le nombre d'affaires de chaque point, lu UNE fois pour la liste.
    nombres = nombres_abordees(ctx.session, [p.id for p in points])
    items = []
    for p in points:
        n = nombres.get(p.id, 0)
        items.append(
            FluxItem(
                id=f"pcs_{p.id}",
                type="point_conseil",
                date=p.valide_le,
                cree_le=p.valide_le,
                titre=titre_point(p.debut, ctx.langue),
                detail=detail_point(n, ctx.langue),
                icon="🤝",
                lien=lien_element("point-cs", p.id) if lien else None,
                meta={"point_id": p.id},
            )
        )
    return items
