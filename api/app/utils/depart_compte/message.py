"""Ce que la personne partie et le conseil reçoivent (#4132).

⚠️ Les courriels sont TRANSACTIONNELS : ils annoncent une fermeture, puis la confirment le jour où
elle a lieu (#4330) ; le profil ne les coupe pas (`test_courriels_transactionnels.py`). Ils ne
disent jamais le motif du conseil : la personne le demande.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from typing import Any, Callable

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.cloche import sonner_systeme
from app.utils.config_site import config_site
from app.utils.dates_fr import date_longue
from app.utils.destinataires import membres_cs_notifiables
from app.utils.email.langue_envoi import selon_langue
from app.utils.langue import langue_des_envois
from app.utils.noms import contexte_personne
from app.utils.textes_legaux.identite import CLE_CONTACT

logger = logging.getLogger("hostachy.depart_compte")

LIEN_PROFIL = "/profil"
LIEN_CONSEIL = "/espace-cs"

#: `envoyer(session, compte, le, ferme) -> bool` — vrai si le courriel est PARTI. `ferme` : le
#: jour est venu, le message confirme ; sinon il annonce.
Envoyer = Callable[[Session, Utilisateur, date, bool], bool]


def _contact(session: Session) -> str:
    """L'adresse que la politique de confidentialité donne : la personne perd l'accès au site."""
    return config_site(session, CLE_CONTACT).get(CLE_CONTACT) or ""


def contexte_fermeture(
    session: Session, compte: Utilisateur, le: date, fermee: bool
) -> dict[str, Any]:
    """Ce que les trois messages disent : à qui, quel jour, si c'est fait, à qui répondre."""
    return {
        "destinataire": contexte_personne(compte),
        "date_fermeture": selon_langue(date_longue, le),
        "fermee": fermee,
        "contact": _contact(session),
    }


def envoyer_le_courriel(session: Session, compte: Utilisateur, le: date, ferme: bool) -> bool:
    """Le facteur réel : le moteur de courriel, qui dit s'il a envoyé."""
    from app.utils.email import send_email

    if not compte.email:
        return False
    contexte = contexte_fermeture(session, compte, le, fermee=ferme)
    if ferme:
        envoi = send_email(
            code="compte_ferme_echeance", to=compte.email, context=contexte, session=session
        )
    else:
        envoi = send_email(
            code="compte_fermeture_depart", to=compte.email, context=contexte, session=session
        )
    return bool(asyncio.run(envoi))


def annoncer_la_fermeture(session: Session, taches: BackgroundTasks, compte: Utilisateur) -> None:
    """Le conseil l'a fermé avant l'heure : le courriel part après la réponse."""
    from app.utils.email import send_email

    if compte.email:
        contexte = contexte_fermeture(session, compte, horloge.aujourd_hui(), fermee=True)
        taches.add_task(
            send_email,
            code="compte_fermeture_depart",
            to=compte.email,
            context=contexte,
        )


def _parti(
    session: Session, compte: Utilisateur, le: date, envoyer: Envoyer, *, ferme: bool
) -> bool:
    """Un envoi qui lève n'est pas parti : la tâche continue."""
    try:
        return envoyer(session, compte, le, ferme)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Courriel de départ, compte %s : %s", compte.id, type(exc).__name__)
        return False


def confirmer(session: Session, compte: Utilisateur, envoyer: Envoyer) -> bool:
    """Le jour annoncé est venu, le compte vient d'être fermé. À appeler APRÈS le commit : un
    courriel non parti ne rouvre rien, l'annonce l'avait précédé. Pas de cloche : la personne ne
    peut plus l'ouvrir."""
    parti = _parti(session, compte, horloge.aujourd_hui(), envoyer, ferme=True)
    if not parti:
        logger.warning("Fermeture du compte %s non confirmée par courriel", compte.id)
    return parti


def prevenir(session: Session, compte: Utilisateur, le: date, envoyer: Envoyer) -> bool:
    """Le courriel, puis la cloche s'il est parti. Ne committe pas."""
    parti = _parti(session, compte, le, envoyer, ferme=False)
    if parti:
        jour = date_longue(le, langue_des_envois(compte))
        _sonner(
            session,
            compte,
            "Votre compte sera fermé",
            f"Plus rien ne vous rattache à la résidence : votre compte se ferme le {jour}.",
        )
    return parti


def dire_qu_il_reste_ouvert(session: Session, compte: Utilisateur) -> None:
    """Le départ est corrigé, ou le conseil le garde : ce qui était annoncé n'aura pas lieu."""
    _sonner(
        session,
        compte,
        "Votre compte reste ouvert",
        "La fermeture qui vous était annoncée est annulée.",
    )


def _sonner(session: Session, compte: Utilisateur, titre: str, corps: str) -> None:
    sonner_systeme(
        session,
        "compte",
        destinataire_id=compte.id,
        type="system",
        titre=titre,
        corps=corps,
        lien=LIEN_PROFIL,
    )


def avertir_le_conseil(session: Session, titre: str, corps: str, lien: str = LIEN_CONSEIL) -> None:
    for membre_id, _ in membres_cs_notifiables(session):
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=membre_id,
            type="system",
            titre=titre,
            corps=corps,
            lien=lien,
        )


__all__ = [
    "Envoyer",
    "annoncer_la_fermeture",
    "avertir_le_conseil",
    "confirmer",
    "dire_qu_il_reste_ouvert",
    "envoyer_le_courriel",
    "prevenir",
]
