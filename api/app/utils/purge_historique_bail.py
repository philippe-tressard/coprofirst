"""L'historique d'un bail s'efface trois ans après sa fin (#3974).

Décidé par Philippe le 23/12/2026 : « 3 ans », le délai pour agir sur un bail
d'habitation (loi du 6 juillet 1989, art. 7-1). Il vaut pour les gestes du bail
(`geste_bail`) ET pour ses badges remis ou repris (`remise_acces`), que rien n'effaçait.

## La règle

- Un bail **en cours** garde tout, quel que soit son âge.
- Un lot loué **sans bail** (rendu, ou retiré par le bailleur, #4055) : trois ans après le geste.
- Un bail **terminé** ou **supprimé** : trois ans comptés du plus tardif de sa date de
  sortie et de son dernier geste. Un bail terminé aujourd'hui avec une sortie d'il y a
  quatre ans garde ainsi la trace de qui l'a terminé ; une clé rendue six mois après le
  départ repousse la fin.
- Le bail écrit au départ d'un locataire **qui n'en avait pas** (#4323) part AVEC son
  historique, à la même échéance : la politique annonce trois ans pour un lot loué sans
  bail. Lui seul, reconnu à son geste `parti_sans_bail` ; un vrai bail reste.

⚠️ La durée est ANNONCÉE par la politique de confidentialité
(`seed/contenus_legaux_destinataires`) : la changer ici, c'est changer ce texte aussi.

La tâche ne lève jamais, et laisse une ligne à chaque passage, rien à retirer compris
(`standards/07`) : un nombre, jamais une personne.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from sqlmodel import Session, col, delete, func, select, update

from app.models.acces import RemiseAcces
from app.models.bailleur import GesteBail, LocationBail, NatureGeste, RemiseObjet, StatutBail
from app.utils import horloge
from app.utils.echeance_contrat import ajouter_mois
from app.utils.types_acces import TYPES_ACCES

logger = logging.getLogger("hostachy.purge_historique_bail")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = "purge_historique_bail"

CONSERVATION_ANS = 3


def echu(fin: date, aujourd_hui: date) -> bool:
    """Trois ans sont-ils passés depuis cette fin ? Le jour même, oui."""
    return ajouter_mois(fin, 12 * CONSERVATION_ANS) <= aujourd_hui


def baux_echus(session: Session, aujourd_hui: date) -> set[int]:
    """Les baux, terminés ou supprimés, dont l'historique a fait son temps."""
    derniers: dict[int, date] = {}
    for modele in (GesteBail, RemiseAcces):
        for bail_id, le in session.exec(
            select(modele.bail_id, func.max(modele.le))
            .where(col(modele.bail_id).is_not(None))
            .group_by(modele.bail_id)
        ).all():
            jour = horloge.a_paris(le).date()
            derniers[bail_id] = max(jour, derniers.get(bail_id, jour))
    existants = {
        id_: (statut, sortie)
        for id_, statut, sortie in session.exec(
            select(LocationBail.id, LocationBail.statut, LocationBail.date_sortie_reelle)
        ).all()
    }
    echus = set()
    for bail_id, dernier in derniers.items():
        statut, sortie = existants.get(bail_id, (StatutBail.termine, None))
        if statut == StatutBail.termine and echu(max(dernier, sortie or dernier), aujourd_hui):
            echus.add(bail_id)
    return echus


def purger_sans_bail(session: Session, aujourd_hui: date) -> int:
    """Les gestes sur un lot loué sans bail, trois ans après chacun. Ne committe pas."""
    echus = [
        id_
        for id_, le in session.exec(
            select(GesteBail.id, GesteBail.le).where(col(GesteBail.bail_id).is_(None))
        ).all()
        if echu(horloge.a_paris(le).date(), aujourd_hui)
    ]
    if echus:
        session.exec(delete(GesteBail).where(col(GesteBail.id).in_(echus)))
    return len(echus)


def ecrits_au_depart(session: Session, baux: set[int]) -> set[int]:
    """Parmi ces baux, ceux que le départ d'un locataire sans bail a fait écrire (#4323)."""
    return set(
        session.exec(
            select(GesteBail.bail_id).where(
                col(GesteBail.bail_id).in_(baux),
                GesteBail.geste == NatureGeste.parti_sans_bail.value,
            )
        ).all()
    )


def effacer_ecrits_au_depart(session: Session, baux: set[int]) -> int:
    """Ces baux-là et ce qui les cite ; aucun badge ne change de mains. Ne committe pas."""
    if not baux:
        return 0
    for type_acces in TYPES_ACCES.values():
        modele = type_acces.modele
        session.exec(update(modele).where(col(modele.bail_id).in_(baux)).values(bail_id=None))
    session.exec(delete(RemiseObjet).where(col(RemiseObjet.bail_id).in_(baux)))
    return session.exec(delete(LocationBail).where(col(LocationBail.id).in_(baux))).rowcount or 0


def purger_historique_bail(
    session: Optional[Session] = None, aujourd_hui: Optional[date] = None
) -> int:
    """La tâche permanente. Rend le nombre de lignes effacées. ⚠️ Ne lève jamais."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    retirees = 0
    try:
        ids = baux_echus(session, aujourd_hui or horloge.aujourd_hui())
        #  Lus avant : la marque part avec les gestes.
        au_depart = ecrits_au_depart(session, ids)
        for modele in (GesteBail, RemiseAcces) if ids else ():
            resultat = session.exec(delete(modele).where(col(modele.bail_id).in_(ids)))
            retirees += resultat.rowcount or 0
        retirees += effacer_ecrits_au_depart(session, au_depart)
        retirees += purger_sans_bail(session, aujourd_hui or horloge.aujourd_hui())
        session.commit()
        logger.info(
            "Historique des baux effacé (fin de plus de %d ans) : %d ligne(s)",
            CONSERVATION_ANS,
            retirees,
        )
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas  # pragma: no cover
        session.rollback()
        logger.warning("Purge de l'historique des baux non faite : %s", exc)
        retirees = 0
    finally:
        if propre:
            session.close()
    return retirees


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 04:44, jouée pour chaque copropriété."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(purger_historique_bail, "purge_historique_bail"),
        "cron",
        hour=4,
        minute=44,
        id="purge_historique_bail",
    )


__all__ = ["CONSERVATION_ANS", "ID_TACHE", "enregistrer", "purger_historique_bail"]
