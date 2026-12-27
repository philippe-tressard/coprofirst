"""Dire qu'un compte reçoit un rôle qui ouvre l'administration ou la supervision.

Le courriel part à tous les administrateurs, celui dont la session a servi compris, et à la personne :
qui n'est pas à l'origine du geste l'apprend sur-le-champ. Aucune préférence ne le coupe. Un seul par
personne : promue administratrice, elle est déjà dans la liste.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.auth.passkeys_avis import contexte_passkey
from app.models.core import RoleUtilisateur, Utilisateur
from app.utils.comptes import comptes_ouverts
from app.utils.email.langue_envoi import selon_langue
from app.utils.noms import nom_affiche
from app.utils.roles_libelles import libelle_role


def prevenir_du_role(
    session: Session,
    cible: Utilisateur,
    role: RoleUtilisateur | str,
    acteur: Utilisateur,
    background_tasks: BackgroundTasks,
) -> None:
    """Met les avis en file. Appelée une fois le rôle posé."""
    from app.utils.email import send_email

    administrateurs = [u for u in comptes_ouverts(session) if u.has_role(RoleUtilisateur.admin)]
    destinataires = {u.id: u for u in [*administrateurs, cible]}.values()
    for user in destinataires:
        if not user.email:
            continue
        contexte = contexte_passkey(session, user)
        contexte["personne"] = {"affiche": nom_affiche(cible.prenom, cible.nom)}
        contexte["acteur"] = {"affiche": nom_affiche(acteur.prenom, acteur.nom)}
        contexte["role"] = {"libelle": selon_langue(libelle_role, role)}
        background_tasks.add_task(
            send_email, code="role_donne_avis", to=user.email, context=contexte
        )
