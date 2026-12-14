"""Les comptes de votes d'une LISTE de sondages ou d'idées, chacun en une requête (#3431).

Le fil (`routers/flux/communaute`) et la liste des idées comptaient les votes élément
par élément — une requête par sondage, par sondage clos pour son option gagnante, par
idée ; `/idees` chargeait même les votes pour les compter. La liste des sondages avait
déjà le motif groupé (`routers/sondages/crud`) : il est écrit ici, une fois.

Chaque fonction prend les identifiants de la liste et rend un dictionnaire ; un
identifiant sans vote n'y figure pas (lire avec `.get(id, 0)`).
"""

from __future__ import annotations

from typing import Iterable

from sqlalchemy import func
from sqlmodel import Session, col, select

from app.models.communaute import OptionSondage, VoteIdee, VoteSondage


def votants_par_sondage(session: Session, ids: Iterable[int]) -> dict[int, int]:
    """Le nombre de votants DISTINCTS de chaque sondage."""
    ids = list(ids)
    if not ids:
        return {}
    lignes = session.exec(
        select(VoteSondage.sondage_id, func.count(func.distinct(VoteSondage.user_id)))
        .where(col(VoteSondage.sondage_id).in_(ids))
        .group_by(VoteSondage.sondage_id)
    ).all()
    return {sondage_id: n for sondage_id, n in lignes}


def gagnants_par_sondage(session: Session, ids: Iterable[int]) -> dict[int, str]:
    """Le libellé de l'option la plus votée de chaque sondage (aucun s'il n'a pas de vote).

    Même règle qu'avant le regroupement : les options de même libellé s'additionnent,
    et l'égalité ne se départage pas (la première que rend la base)."""
    ids = list(ids)
    if not ids:
        return {}
    nb = func.count(VoteSondage.id)
    lignes = session.exec(
        select(OptionSondage.sondage_id, OptionSondage.libelle, nb)
        .join(VoteSondage, VoteSondage.option_id == OptionSondage.id)
        .where(col(OptionSondage.sondage_id).in_(ids))
        .group_by(OptionSondage.sondage_id, OptionSondage.libelle)
        .order_by(OptionSondage.sondage_id, nb.desc())
    ).all()
    gagnants: dict[int, str] = {}
    for sondage_id, libelle, _n in lignes:
        gagnants.setdefault(sondage_id, libelle)
    return gagnants


def votes_par_idee(session: Session, ids: Iterable[int]) -> dict[int, int]:
    """Le nombre de votes de chaque idée."""
    ids = list(ids)
    if not ids:
        return {}
    lignes = session.exec(
        select(VoteIdee.idee_id, func.count(VoteIdee.id))
        .where(col(VoteIdee.idee_id).in_(ids))
        .group_by(VoteIdee.idee_id)
    ).all()
    return {idee_id: n for idee_id, n in lignes}


def idees_votees_par(session: Session, ids: Iterable[int], user_id: int) -> set[int]:
    """Les idées de la liste pour lesquelles ce compte a voté."""
    ids = list(ids)
    if not ids:
        return set()
    return set(
        session.exec(
            select(VoteIdee.idee_id).where(
                col(VoteIdee.idee_id).in_(ids), VoteIdee.user_id == user_id
            )
        ).all()
    )


__all__ = ["gagnants_par_sondage", "idees_votees_par", "votants_par_sondage", "votes_par_idee"]
