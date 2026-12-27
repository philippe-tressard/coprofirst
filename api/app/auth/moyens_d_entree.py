"""Ce qui ouvre un compte sans son mot de passe — passkeys, Google, Apple —, revu après une
réinitialisation.

Qui réinitialise son mot de passe veut souvent reprendre la main sur son compte. Rien ne se retire
seul : la personne se servirait encore de sa passkey. Le courriel lui dit ce qui ouvre toujours son
compte, et le site lui demande, ligne par ligne, ce qu'elle garde.

## Les règles

- **La question ne se pose qu'à qui avait un mot de passe** : le premier mot de passe d'un compte
  créé par Google ou Apple se choisit par le même lien, et rien n'est à reprendre.
- **La réponse redemande le mot de passe** : seul son titulaire connaît celui qu'il vient de choisir.
- **Elle porte sur tout, et sur rien d'autre** : une ligne oubliée, ou apparue depuis, refuse.
- **Sans réponse, le compte reste ouvert** et la question revient à la connexion suivante
  (`Utilisateur.moyens_a_revoir`). Les apps, qui ne connaissent pas l'écran, n'en sont pas gênées.
"""

from __future__ import annotations

from typing import Literal, NamedTuple

from fastapi import BackgroundTasks, HTTPException
from sqlmodel import Session

from app.auth import identites_externes, oidc, passkeys
from app.auth.passkey_admin import exiger_une_passkey_restante
from app.auth.passkeys_avis import contexte_passkey
from app.models.core import Utilisateur
from app.models.identites import IdentiteExterne
from app.models.passkeys import Passkey
from app.utils.journal_securite import journaliser_securite

LISTE_CHANGEE = "Cette liste a changé : relisez-la, puis répondez pour chaque ligne."


class Moyen(NamedTuple):
    genre: Literal["passkey", "identite"]
    id: int


def _du_compte(session: Session, user: Utilisateur) -> dict[Moyen, Passkey | IdentiteExterne]:
    return {
        **{Moyen("passkey", p.id): p for p in passkeys.passkeys_du_compte(session, user)},
        **{Moyen("identite", i.id): i for i in identites_externes.liens_du_compte(session, user)},
    }


def _nom(objet: Passkey | IdentiteExterne) -> str:
    return objet.nom if isinstance(objet, Passkey) else oidc.nom_du_fournisseur(objet.fournisseur)


def a_revoir(session: Session, user: Utilisateur) -> bool:
    """La question est-elle encore posée ? Tout retirer depuis le profil y répond aussi."""
    return user.moyens_a_revoir and bool(_du_compte(session, user))


def demander_la_revue(
    session: Session, user: Utilisateur, background_tasks: BackgroundTasks
) -> None:
    """Après une réinitialisation. Ne valide pas la transaction."""
    from app.utils.email import send_email

    moyens = _du_compte(session, user)
    user.moyens_a_revoir = bool(moyens)
    session.add(user)
    if not moyens:
        return
    contexte = contexte_passkey(session, user)
    contexte["moyens"] = [_nom(objet) for objet in moyens.values()]
    background_tasks.add_task(
        send_email, code="moyens_d_entree_avis", to=user.email, context=contexte
    )


def repondre(
    session: Session,
    user: Utilisateur,
    garder: list[Moyen],
    retirer: list[Moyen],
    jeton_courant: str | None,
) -> None:
    """Retire ce que la personne n'a pas gardé. Ne valide pas la transaction."""
    moyens = _du_compte(session, user)
    if sorted([*garder, *retirer]) != sorted(moyens):
        raise HTTPException(409, LISTE_CHANGEE)
    a_retirer = [moyens[m] for m in retirer]
    if nombre := sum(isinstance(objet, Passkey) for objet in a_retirer):
        exiger_une_passkey_restante(session, user, retirees=nombre)
    for objet in a_retirer:
        if isinstance(objet, Passkey):
            passkeys.retirer(session, user, objet, jeton_courant)
        else:
            identites_externes.retirer(session, user, objet, jeton_courant)
    user.moyens_a_revoir = False
    session.add(user)
    journaliser_securite(
        "moyens_d_entree_revus",
        acteur_id=user.id,
        cible_id=user.id,
        detail=f"gardes={len(garder)} retires={len(retirer)}",
    )
