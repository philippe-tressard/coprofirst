"""Le message de bienvenue d'un compte, au groupe de la résidence (#4342).

## La demande (29/12/2026)

« Envoie aussi le message de bienvenue sur le WhatsApp (par défaut et à confirmer par le
CS) ». La case est cochée d'avance à l'écran du conseil, qui confirme en validant ; le
serveur, lui, n'envoie rien qu'on ne lui demande — une app publiée qui ne connaît pas la
case n'envoie donc rien, ni l'arrivant qui se déclare seul au profil.

## Ce que le groupe lit

Le nom et le bâtiment, recomposés ici : l'actualité porte aussi l'étage et l'ancien
occupant, que l'arrivant a donnés pour l'application seule (arbitrage n° 99), et il a pu
en réécrire le texte.

## Une fois par personne

`Utilisateur.bienvenue_groupe_le` retient l'envoi : l'accueil se rejoue, le message non.
Qui a déjà été accueilli depuis Baux (`bienvenue_locataire`) ne l'est pas une seconde fois :
le conseil y avait déjà choisi, groupe compris.

## Un envoi manqué ne compte pas

Le message part en tâche de fond, après la réponse : ni le compte ni l'accueil n'en
dépendent, et la réponse dit « programmé », jamais « envoyé ». Un ÉCHEC — rien n'a atteint le
groupe — oublie l'envoi, et le conseil peut le refaire ; un envoi INCERTAIN le garde : le
groupe l'a peut-être lu (`utils/whatsapp`). L'administration en est avertie par le canal.
"""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import BackgroundTasks
from sqlmodel import Session, col, select

from app.models.core import Ticket, Utilisateur, WhatsAppLog
from app.utils import horloge
from app.utils.annonce_arrivee import annonce_existante, texte_du_groupe
from app.utils.bienvenue_locataire import accueilli_par_le_conseil
from app.utils.diffusion import config_diffusion
from app.utils.liens import LIEN_CONSIGNES
from app.utils.visibility import reservee_au_conseil
from app.utils.whatsapp import STATUT_ECHEC

#: Ce qu'il est advenu du message : l'écran le dit, une case cochée n'est pas un envoi.
IssueGroupe = Literal[
    "non_demande", "programme", "deja_envoye", "diffusion_eteinte", "sans_annonce"
]


def retenir(session: Session, user: Utilisateur) -> tuple[IssueGroupe, Optional[Ticket]]:
    """Décide de l'envoi et le retient, AVANT le commit. Ne committe pas.

    Le compte est verrouillé, puis relu : deux membres du conseil qui valident ensemble
    enverraient deux messages.
    """
    session.flush()
    session.exec(
        select(Utilisateur)
        .where(Utilisateur.id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    annonce = annonce_existante(session, user.id)
    if user.bienvenue_groupe_le or accueilli_par_le_conseil(session, user):
        return "deja_envoye", None
    if annonce is None or reservee_au_conseil(annonce):
        return "sans_annonce", None
    if config_diffusion(session) is None:
        return "diffusion_eteinte", None
    user.bienvenue_groupe_le = horloge.maintenant()
    session.add(user)
    return "programme", annonce


def envoyer(
    session: Session,
    annonce: Ticket,
    user: Utilisateur,
    membre: Utilisateur,
    background_tasks: BackgroundTasks,
) -> None:
    """Fait partir le message retenu, APRÈS le commit, par la porte de toute actualité."""
    from app.routers.tickets.actualite import diffuser_actualite

    titre, corps = texte_du_groupe(session, user)
    diffuser_actualite(
        session,
        annonce,
        membre,
        background_tasks,
        whatsapp=True,
        texte_whatsapp=(titre, corps),
        #  Le groupe lit déjà tout le message : le lien mène aux consignes qu'il cite (#3969).
        page_whatsapp=LIEN_CONSIGNES,
    )
    #  Les tâches de fond se jouent dans l'ordre : le verdict de l'envoi est écrit quand elle passe.
    background_tasks.add_task(oublier_si_echec, user.id, titre)


def oublier_si_echec(user_id: int, titre: str) -> None:
    """Rend le geste au conseil quand le message n'a pas atteint le groupe."""
    from app import contexte

    with contexte.nouvelle_session() as session:
        user = session.get(Utilisateur, user_id)
        if user is None or user.bienvenue_groupe_le is None:
            return
        statut = session.exec(
            select(WhatsAppLog.statut)
            .where(WhatsAppLog.label == titre, WhatsAppLog.envoye_le >= user.bienvenue_groupe_le)
            .order_by(col(WhatsAppLog.id).desc())
        ).first()
        if statut == STATUT_ECHEC:
            user.bienvenue_groupe_le = None
            session.add(user)
            session.commit()


__all__ = ["IssueGroupe", "envoyer", "oublier_si_echec", "retenir"]
