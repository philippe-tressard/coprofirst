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
"""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import BackgroundTasks
from sqlmodel import Session, select

from app.models.core import Ticket, Utilisateur
from app.utils import horloge
from app.utils.annonce_arrivee import annonce_existante, texte_du_groupe
from app.utils.bienvenue_locataire import accueilli_par_le_conseil
from app.utils.diffusion import config_diffusion
from app.utils.liens import LIEN_CONSIGNES
from app.utils.visibility import reservee_au_conseil

#: Ce qu'il est advenu du message : l'écran le dit, une case cochée n'est pas un envoi.
IssueGroupe = Literal["non_demande", "envoye", "deja_envoye", "diffusion_eteinte"]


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
    if annonce is None or reservee_au_conseil(annonce) or config_diffusion(session) is None:
        return "diffusion_eteinte", None
    user.bienvenue_groupe_le = horloge.maintenant()
    session.add(user)
    return "envoye", annonce


def envoyer(
    session: Session,
    annonce: Ticket,
    user: Utilisateur,
    membre: Utilisateur,
    background_tasks: BackgroundTasks,
) -> None:
    """Fait partir le message retenu, APRÈS le commit, par la porte de toute actualité."""
    from app.routers.tickets.actualite import diffuser_actualite

    diffuser_actualite(
        session,
        annonce,
        membre,
        background_tasks,
        whatsapp=True,
        texte_whatsapp=texte_du_groupe(session, user),
        #  Le groupe lit déjà tout le message : le lien mène aux consignes qu'il cite (#3969).
        page_whatsapp=LIEN_CONSIGNES,
    )


__all__ = ["IssueGroupe", "envoyer", "retenir"]
