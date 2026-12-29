"""Le passage quotidien : relever les départs, prévenir, fermer (#4132).

1. **Relever** — un compte de nouveau rattaché, ou dont le départ n'existe plus, perd sa ligne ;
   s'il était prévenu, il apprend qu'il reste ouvert. Un départ dont la date change se
   ré-annonce. Un compte fermé puis rouvert repart de zéro : nouveau message, nouveau délai.
2. **Prévenir** — au plus `MESSAGES_PAR_PASSAGE`, le départ le plus récent d'abord. La date ne
   s'écrit QUE si le courriel est parti ; sinon le conseil l'apprend, une fois, et le message se
   retente aux passages suivants.
3. **Fermer** — ceux dont le jour est venu, relus juste avant ; aucun si leur nombre dépasse
   `FERMETURES_MAX`. Chacun en reçoit la confirmation, une fois la fermeture enregistrée (#4330).

⚠️ Ne lève jamais, et laisse une ligne à chaque passage. Un passage manqué décale d'un jour, dans
le sens du compte ouvert.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

from sqlmodel import Session, col, select

from app.models.core import Utilisateur
from app.models.departs import DepartCompte
from app.utils import horloge
from app.utils.comptes import comptes_ouverts
from app.utils.depart_compte import message, regles
from app.utils.depart_compte.fermeture import fermer_apres_depart

logger = logging.getLogger("hostachy.depart_compte")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = "fermeture_comptes_partis"


def _relever(session: Session, ouverts: dict[int, Utilisateur]) -> list[DepartCompte]:
    """Les lignes des comptes ouverts et partis, à jour. Ne committe pas."""
    #  Désactivé par l'administration : rouvert, il repartira de zéro.
    for ligne in session.exec(
        select(DepartCompte).where(
            col(DepartCompte.utilisateur_id).not_in(list(ouverts)),
            col(DepartCompte.ferme_le).is_(None),
        )
    ).all():
        session.delete(ligne)
    rattaches, departs = regles.rattaches(session), regles.departs(session)
    lignes = regles.lignes_de(session, ouverts)
    for compte_id, ligne in list(lignes.items()):
        depart: Optional[date] = departs.get(compte_id)
        revenu = compte_id in rattaches or (depart is None and ligne.garde_le is None)
        if revenu or ligne.ferme_le is not None:
            if revenu and ligne.prevenu_le and not (ligne.garde_le or ligne.ferme_le):
                message.dire_qu_il_reste_ouvert(session, ouverts[compte_id])
            session.delete(lignes.pop(compte_id))
    session.flush()
    for compte_id in ouverts.keys() - rattaches:
        depart = departs.get(compte_id)
        if depart is None:
            continue
        ligne = lignes.get(compte_id)
        if ligne is None:
            ligne = DepartCompte(utilisateur_id=compte_id, depart_le=depart)
            lignes[compte_id] = ligne
        elif ligne.depart_le != depart:
            #  Le jour annoncé n'est plus le bon : il se ré-annonce.
            ligne.depart_le, ligne.prevenu_le = depart, None
        session.add(ligne)
    session.flush()
    return list(lignes.values())


def _annoncer(
    session: Session,
    compte: Utilisateur,
    ligne: DepartCompte,
    envoyer: message.Envoyer,
    deja_dit: bool,
) -> bool:
    le = regles.ferme_le_jour(ligne.depart_le, horloge.aujourd_hui())
    parti = message.prevenir(session, compte, le, envoyer)
    if parti:
        ligne.prevenu_le, ligne.echec_envoi_le = horloge.maintenant(), None
    else:
        if ligne.echec_envoi_le is None and not deja_dit:
            message.avertir_le_conseil(
                session,
                "Un message de départ n'est pas parti",
                "La liste des départs dit qui n'a pas pu être prévenu : ces comptes restent "
                "ouverts.",
            )
        ligne.echec_envoi_le = horloge.maintenant()
    session.add(ligne)
    session.commit()
    return parti


def _passage(session: Session, envoyer: message.Envoyer) -> dict[str, int]:
    #  Le verrou : une décision du conseil attend la fin du relevé, ou le relevé la voit.
    session.exec(select(DepartCompte.id).with_for_update()).all()
    ouverts = {c.id: c for c in comptes_ouverts(session)}
    lignes = _relever(session, ouverts)
    session.commit()

    a_prevenir = [ligne for ligne in lignes if not (ligne.prevenu_le or ligne.garde_le)]
    a_prevenir.sort(key=lambda ligne: ligne.depart_le, reverse=True)
    #  Ceux dont le message a échoué passent après : ils ne retiennent pas les autres.
    a_prevenir.sort(key=lambda ligne: ligne.echec_envoi_le or datetime.min)
    rendu = {"prevenus": 0, "echecs_envoi": 0, "fermes": 0, "suspendus": 0}
    for ligne in a_prevenir[: regles.MESSAGES_PAR_PASSAGE]:
        #  Relue sous verrou : le conseil a pu décider pendant l'envoi précédent.
        session.refresh(ligne, with_for_update=True)
        if ligne.garde_le or ligne.ferme_le:
            session.commit()
            continue
        deja_dit = rendu["echecs_envoi"] > 0
        parti = _annoncer(session, ouverts[ligne.utilisateur_id], ligne, envoyer, deja_dit)
        rendu["prevenus" if parti else "echecs_envoi"] += 1

    #  Relus : le temps des envois, quelqu'un a pu revenir, ou le conseil décider.
    session.expire_all()
    partis = regles.comptes_sans_lien(session)
    echus = [
        ligne
        for ligne in regles.lignes_de(session, partis).values()
        if (le := regles.echeance(ligne)) is not None and le <= horloge.aujourd_hui()
    ]
    if len(echus) > regles.FERMETURES_MAX:
        rendu["suspendus"] = len(echus)
        logger.warning(
            "Fermeture des comptes partis SUSPENDUE : %d compte(s), au-delà de %d. Aucun fermé — "
            "horloge, base restaurée ?",
            len(echus),
            regles.FERMETURES_MAX,
        )
        message.avertir_le_conseil(
            session,
            "Fermeture des comptes suspendue",
            "Trop de comptes devaient se fermer le même jour : aucun ne l'a été. Fermez-les "
            "depuis la liste des départs, ou gardez-les ouverts.",
        )
        session.commit()
        return rendu
    for ligne in echus:
        session.refresh(ligne, with_for_update=True)
        compte = partis[ligne.utilisateur_id]
        if regles.echeance(ligne) and ligne.ferme_le is None and compte.actif:
            fermer_apres_depart(session, compte, ligne)
            rendu["fermes"] += 1
            message.confirmer(session, compte, envoyer)
    session.commit()
    return rendu


def fermer_les_comptes_partis(
    session: Optional[Session] = None, envoyer: Optional[message.Envoyer] = None
) -> dict[str, int]:
    """La tâche permanente. Rend le compte rendu du passage."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    try:
        rendu = _passage(session, envoyer or message.envoyer_le_courriel)
        logger.info(
            "Comptes partis : %d prévenu(s), %d message(s) non parti(s), %d fermé(s), "
            "%d suspendu(s)",
            rendu["prevenus"],
            rendu["echecs_envoi"],
            rendu["fermes"],
            rendu["suspendus"],
        )
        return rendu
    except Exception as exc:  # noqa: BLE001 — une tâche planifiée ne lève pas
        session.rollback()
        logger.warning("Fermeture des comptes partis non faite : %s", type(exc).__name__)
        return {}
    finally:
        if propre:
            session.close()


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 08:20 : le message part à une heure où il se lit."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(fermer_les_comptes_partis, "fermeture_comptes_partis"),
        "cron",
        hour=8,
        minute=20,
        id="fermeture_comptes_partis",
    )


__all__ = ["ID_TACHE", "enregistrer", "fermer_les_comptes_partis"]
