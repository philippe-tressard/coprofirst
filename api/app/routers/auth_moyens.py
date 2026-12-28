"""Garder ou retirer ce qui ouvre le compte sans mot de passe — les règles : `auth/moyens_d_entree`.

La liste elle-même se lit par `GET /auth/passkeys` et `GET /auth/identites`.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Cookie, Depends, Request
from pydantic import Field
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.auth.moyens_d_entree import Moyen, repondre
from app.auth.preuve_identite import exiger_preuve
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas import UserRead
from app.schemas_communs import CorpsRecu
from app.utils.lecture_utilisateur import construire_user_read
from app.utils.limiter import LIMITE_SECRET_EPROUVE, limiter

router = APIRouter(prefix="/auth/moyens-d-entree", tags=["auth"])


class MoyenDesigne(CorpsRecu):
    genre: Literal["passkey", "identite"]
    id: int


class Revue(CorpsRecu):
    mot_de_passe: str
    garder: list[MoyenDesigne] = Field(max_length=50)
    retirer: list[MoyenDesigne] = Field(max_length=50)


def _moyens(designes: list[MoyenDesigne]) -> list[Moyen]:
    return [Moyen(d.genre, d.id) for d in designes]


@router.post("/revue", response_model=UserRead)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def repondre_a_la_revue(
    request: Request,
    body: Revue,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    refresh_token: str | None = Cookie(default=None),
):
    """Une réponse par moyen d'entrer du compte ; ce qui est retiré ferme les autres sessions."""
    exiger_preuve(user, body.mot_de_passe, detail="revue des moyens d'entrer")
    repondre(session, user, _moyens(body.garder), _moyens(body.retirer), refresh_token)
    session.commit()
    return construire_user_read(user, session, request)
