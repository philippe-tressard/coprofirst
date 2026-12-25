"""Prouver que c'est bien vous : la porte des gestes qu'une session ouverte n'autorise pas.

## Pourquoi une porte (#3775, lot 2)

Quatre gestes redemandent le mot de passe à qui est déjà connecté, parce qu'une session
laissée ouverte ou volée ne doit pas y suffire : changer de mot de passe, changer
d'adresse, ajouter une passkey, demander la suppression du compte. Chacun écrivait sa
copie de l'épreuve — vérifier, journaliser, refuser —, et chacune tenait pour acquis que
le compte A un mot de passe. Un compte sans mot de passe (créé par Google ou Apple)
aurait levé une erreur interne dans les quatre.

## La règle

- le compte a un mot de passe : il est exigé, et rien d'autre ne le remplace ;
- il n'en a pas : le geste est refusé, et la phrase dit comment en poser un (« Mot de
  passe oublié », qui prouve la boîte aux lettres). Jamais d'accord tacite : une saisie
  vide n'est pas la preuve d'un mot de passe absent.

🔒 `tests/test_preuve_identite.py` : les quatre gestes sur un compte sans mot de passe, et
aucun autre appelant de `verify_password`.
"""

from __future__ import annotations

from fastapi import HTTPException

from app.auth.jwt import verify_password
from app.models.core import Utilisateur
from app.utils.journal_securite import journaliser_securite
from app.utils.mots_de_passe import MOT_DE_PASSE_INCORRECT

SANS_MOT_DE_PASSE = (
    "Votre compte n’a pas de mot de passe : posez-en un par « Mot de passe oublié », "
    "sur la page de connexion, puis recommencez."
)


def exiger_preuve(
    user: Utilisateur, mot_de_passe: str | None, *, detail: str = "mot de passe actuel"
) -> None:
    """400 si `mot_de_passe` n'est pas celui de `user` — qui agit, pas forcément la cible.

    `detail` : ce que la ligne du journal dit du geste.
    """
    if not user.hashed_password:
        journaliser_securite(
            "connexion_refusee", cible_id=user.id, detail=f"{detail} — compte sans mot de passe"
        )
        raise HTTPException(400, SANS_MOT_DE_PASSE)
    if not verify_password(mot_de_passe or "", user.hashed_password):
        journaliser_securite("connexion_refusee", cible_id=user.id, detail=detail)
        raise HTTPException(400, MOT_DE_PASSE_INCORRECT)
