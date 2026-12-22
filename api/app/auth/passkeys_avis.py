"""Prévenir la personne qu'une passkey vient d'être ajoutée à son compte (#3775).

Une passkey est un moyen DURABLE d'entrer : qui tient une session ouverte et le mot de
passe peut en poser une et revenir quand il veut. Le courriel part donc à chaque ajout,
à l'adresse du compte, et aucune préférence de notification ne le coupe — même famille
que l'avis de changement d'adresse (`utils/verification_adresse`, #1549).

Le lien de secours de l'administrateur qui doit présenter sa passkey (lot 1b,
`auth/passkey_admin`) part par le même chemin : l'adresse du compte, rien qui le coupe.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.models.core import Utilisateur
from app.utils.config_site import lire_cles
from app.utils.liens import adresse_du_site, nom_site


def prevenir_de_l_ajout(
    session: Session, user: Utilisateur, nom_passkey: str, background_tasks: BackgroundTasks
) -> None:
    """Met en file l'avis « passkey ajoutée » — sans `destinataire_id` : comme le mot de
    passe oublié, il ne se laisse couper par aucune préférence
    (`test_courriels_transactionnels.py`)."""
    from app.utils.email import send_email

    contexte = contexte_passkey(session, user)
    contexte["passkey_nom"] = nom_passkey
    background_tasks.add_task(
        send_email, code="passkey_ajoutee_avis", to=user.email, context=contexte
    )


def envoyer_le_lien_de_secours(
    session: Session, user: Utilisateur, jeton: str, background_tasks: BackgroundTasks
) -> None:
    """Le lien de secours de l'administrateur qui doit présenter sa passkey (lot 1b) :
    à l'adresse du compte seulement, sans préférence qui le coupe."""
    from app.utils.email import send_email

    contexte = contexte_passkey(session, user)
    contexte["lien"] = f"{adresse_du_site()}/auth/passkeys-secours?jeton={jeton}"
    background_tasks.add_task(
        send_email, code="passkeys_lien_de_secours", to=user.email, context=contexte
    )


def contexte_passkey(session: Session, user: Utilisateur) -> dict:
    """Ce que les deux courriels des passkeys partagent — une fonction `contexte_*`, que
    `test_email_contexte_appel.py` sait lire."""
    return {
        "destinataire": {"prenom": user.prenom},
        "residence": {"nom": nom_site(lire_cles(session, ("site_nom",)).get("site_nom"))},
        "app": {"url": adresse_du_site()},
    }
