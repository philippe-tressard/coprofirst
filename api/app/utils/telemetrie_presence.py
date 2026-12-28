"""Combien de PERSONNES sont venues un mois donné (#4263, 28/12/2026).

L'agrégat mensuel additionnait les uniques de chaque jour : qui vient dix jours comptait
dix fois, sous le nom d'« uniques ». Un mois affichait plus d'utilisateurs que la
copropriété n'a de comptes.

Un mois terminé se compte donc sur `presence_mensuelle` (un compte, un mois, « venu »), une
seule fois, la nuit où il s'agrège, et le NOMBRE se garde dans `telemetry_monthly` :

- la présence s'efface quand un compte refuse la mesure ou disparaît, et part à 12 mois.
  Relue à chaque affichage, elle ferait baisser après coup un mois déjà passé ;
- le nombre ne désigne personne : il vit ce que vivent les agrégats sans compte ;
- il s'écrit en deux séries disjointes, gestionnaire du site et autres, comme les vues :
  le filtre vaut aussi pour lui, alors que la présence ne dit pas qui gérait.

La ligne se reconnaît à son `action` : page « total », action `ACTION_VENUS`, aucune vue. Sa
seule PRÉSENCE dit que le mois est compté. Un mois sans elle (la table des présences n'existait
pas encore, ou n'en couvre qu'une partie) n'a pas de nombre : il ne se devine pas.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Collection, Optional

from sqlalchemy import func
from sqlmodel import Session, select

from app.models.telemetrie import (
    PAGE_TOTAL,
    RETENTION_DAILY_JOURS,
    PresenceMensuelle,
    TelemetryDaily,
    TelemetryEvent,
    TelemetryMonthly,
)
from app.utils import horloge
from app.utils.echeance_contrat import ajouter_mois

#: L'`action` de la ligne qui porte les personnes distinctes d'un mois.
ACTION_VENUS = "venus"


def _presents(session: Session, mois: str) -> set[int]:
    return set(
        session.exec(select(PresenceMensuelle.user_id).where(PresenceMensuelle.mois == mois)).all()
    )


# ── L'écriture, appelée par `telemetry_aggregation` ──────────────────────────


def _debut_de_la_table(session: Session) -> Optional[str]:
    """Le premier mois que la présence couvre EN ENTIER ; `None` si elle est vide.

    Son premier mois est entamé si des comptes étaient déjà mesurés avant lui : la table est
    née pendant ce mois-là. Sinon la mesure et elle ont commencé ensemble, et il est complet.
    """
    premier = session.exec(select(func.min(PresenceMensuelle.mois))).one()
    if premier is None:
        return None
    mesure = session.exec(
        select(func.min(TelemetryMonthly.mois)).where(
            TelemetryMonthly.page == PAGE_TOTAL, TelemetryMonthly.utilisateurs_uniques > 0
        )
    ).one()
    entame = mesure is not None and mesure < premier
    return _mois_voisin(premier, 1) if entame else premier


def _pic_du_mois(session: Session, mois: str) -> int:
    """Les uniques du jour le plus fréquenté : le mois ne peut pas en compter moins."""
    par_jour = session.exec(
        select(func.sum(TelemetryDaily.utilisateurs_uniques))
        .where(TelemetryDaily.jour.startswith(mois), TelemetryDaily.page == PAGE_TOTAL)
        .group_by(TelemetryDaily.jour)
    ).all()
    return max(par_jour, default=0)


def mois_a_compter(session: Session, now_paris: date) -> dict[str, set[int]]:
    """Les mois terminés, agrégés et bien couverts qui n'ont pas encore leur nombre, et qui
    y est venu. Un mois mal couvert n'y est pas : il reste sans nombre."""
    depuis = _debut_de_la_table(session)
    if depuis is None:
        return {}
    #  Le mois où tombe la purge du journalier a déjà perdu des jours : son pic baisse, et un
    #  mois écarté hier passerait pour couvert.
    purge = (now_paris - timedelta(days=RETENTION_DAILY_JOURS)).strftime("%Y-%m")
    deja = select(TelemetryMonthly.mois).where(TelemetryMonthly.action == ACTION_VENUS)
    candidats = session.exec(
        select(TelemetryMonthly.mois)
        .where(
            TelemetryMonthly.mois >= depuis,
            TelemetryMonthly.mois > purge,
            TelemetryMonthly.mois < now_paris.strftime("%Y-%m"),
            TelemetryMonthly.mois.notin_(deja),
        )
        .distinct()
    ).all()
    presents = {mois: _presents(session, mois) for mois in candidats}
    return {m: venus for m, venus in presents.items() if len(venus) >= _pic_du_mois(session, m)}


def compter_les_mois_finis(
    session: Session, now_paris: date, gestionnaire_id: Optional[int]
) -> None:
    """Fige les personnes de chaque mois à compter — sans `commit`. Un mois déjà compté ne
    l'est plus jamais : un refus de la mesure, plus tard, ne réécrit pas le passé."""
    for mois, presents in mois_a_compter(session, now_paris).items():
        du_gestionnaire = presents & {gestionnaire_id}
        for gestionnaire, venus in ((True, du_gestionnaire), (False, presents - du_gestionnaire)):
            session.add(
                TelemetryMonthly(
                    mois=mois,
                    page=PAGE_TOTAL,
                    action=ACTION_VENUS,
                    utilisateurs_uniques=len(venus),
                    gestionnaire=gestionnaire,
                )
            )


# ── La lecture, appelée par `telemetrie_tableau` ─────────────────────────────


def _mois_voisin(mois: str, n: int) -> str:
    return ajouter_mois(date.fromisoformat(f"{mois}-01"), n).isoformat()[:7]


def _venus_a_ce_jour(session: Session, mois: str, exclus: Collection[int]) -> int:
    """Les personnes d'un mois que la nuit n'a pas fini d'écrire : la présence des jours
    agrégés, et les évènements des derniers. Les évènements seuls perdraient le 1ᵉʳ d'un
    mois de 31 jours, que la purge entame le dernier jour."""
    debut = horloge.debut_du_jour_utc(date.fromisoformat(f"{mois}-01"))
    fin = horloge.debut_du_jour_utc(date.fromisoformat(f"{_mois_voisin(mois, 1)}-01"))
    recents = session.exec(
        select(TelemetryEvent.user_id)
        .where(
            TelemetryEvent.cree_le >= debut,
            TelemetryEvent.cree_le < fin,
            TelemetryEvent.user_id.isnot(None),
        )
        .distinct()
    ).all()
    return len((_presents(session, mois) | set(recents)) - set(exclus))


def personnes_par_mois(
    session: Session, depuis: str, mois_courant: str, filtre: list, exclus: Collection[int]
) -> dict[str, int]:
    """Les personnes distinctes de chaque mois depuis `depuis` ; un mois ABSENT est inconnu.

    `filtre` porte sur `telemetry_monthly`, `exclus` sur les comptes : les deux formes du
    même choix « sans le gestionnaire du site » (`telemetrie_lecture.Lecture`).
    """
    comptes = session.exec(
        select(TelemetryMonthly.mois, func.sum(TelemetryMonthly.utilisateurs_uniques))
        .where(TelemetryMonthly.mois >= depuis, TelemetryMonthly.action == ACTION_VENUS, *filtre)
        .group_by(TelemetryMonthly.mois)
    ).all()
    personnes = {mois: n for mois, n in comptes}
    #  Le mois en cours, et le précédent tant que la nuit du 1ᵉʳ ne l'a pas agrégé.
    precedent = _mois_voisin(mois_courant, -1)
    agrege = session.exec(
        select(TelemetryMonthly.id).where(TelemetryMonthly.mois == precedent).limit(1)
    ).first()
    for mois in [mois_courant] if agrege else [precedent, mois_courant]:
        if n := _venus_a_ce_jour(session, mois, exclus):
            personnes[mois] = n
    return personnes
