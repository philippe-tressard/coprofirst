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
from app.utils.pourcentages import part_en_pourcent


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


def resultats_par_sondage(session: Session, ids: Iterable[int]) -> dict[int, list[dict]]:
    """Les décomptes de chaque sondage : ses options dans l'ordre, chacune avec son nombre
    de votes et sa PART en pour cent (`part_en_pourcent`, #3060), en deux requêtes.

    Ne décide PAS si les décomptes peuvent partir : l'appelant ne passe que les sondages
    dont `resultats_sondage_visibles` le permet (#397). Servi à la fiche et à la liste,
    qui trace les barres sur la carte (#3829) : un seul calcul, aucun écran ne le refait.
    """
    ids = list(ids)
    if not ids:
        return {}
    options = session.exec(
        select(OptionSondage)
        .where(col(OptionSondage.sondage_id).in_(ids))
        .order_by(OptionSondage.sondage_id, OptionSondage.ordre, OptionSondage.id)
    ).all()
    votes = dict(
        session.exec(
            select(VoteSondage.option_id, func.count(VoteSondage.id))
            .where(col(VoteSondage.sondage_id).in_(ids))
            .group_by(VoteSondage.option_id)
        ).all()
    )
    resultats: dict[int, list[dict]] = {i: [] for i in ids}
    for o in options:
        resultats[o.sondage_id].append(
            {
                "id": o.id,
                "libelle": o.libelle,
                "ordre": o.ordre,
                "champ_libre": o.champ_libre,
                "nb_votes": votes.get(o.id, 0),
            }
        )
    for lignes in resultats.values():
        total = sum(ligne["nb_votes"] for ligne in lignes)
        for ligne in lignes:
            ligne["part"] = part_en_pourcent(ligne["nb_votes"], total)
    return resultats


def reponses_libres_par_option(session: Session, sondage_id: int) -> dict[int, list[str]]:
    """Les précisions écrites dans le champ libre, par option, dans l'ordre des votes."""
    lignes = session.exec(
        select(VoteSondage.option_id, VoteSondage.reponse_libre)
        .where(VoteSondage.sondage_id == sondage_id)
        .order_by(VoteSondage.id)
    ).all()
    libres: dict[int, list[str]] = {}
    for option_id, texte in lignes:
        if texte and texte.strip():
            libres.setdefault(option_id, []).append(texte)
    return libres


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


__all__ = [
    "gagnants_par_sondage",
    "idees_votees_par",
    "reponses_libres_par_option",
    "resultats_par_sondage",
    "votants_par_sondage",
    "votes_par_idee",
]
