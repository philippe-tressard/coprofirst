"""Router auth/arrivée — ce que la personne dit de son arrivée ou de son achat (#4130).

Les mêmes réponses que le bloc facultatif de l'inscription, données plus tard ou corrigées.
"""

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_arrivee import ArriveeLue, ArriveeSaisie
from app.utils import arrivee_declaree
from app.utils.arrivee_avis import avertir_le_conseil
from app.utils.arrivee_lecture import lire_la_mienne
from app.utils.limiter import LIMITE_LECTURE_AUTHENTIFIEE, LIMITE_PREFERENCE, limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me/arrivee", response_model=ArriveeLue)
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def mon_arrivee(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    return lire_la_mienne(session, user)


@router.put("/me/arrivee", response_model=ArriveeLue)
@limiter.limit(LIMITE_PREFERENCE)
def enregistrer_mon_arrivee(
    request: Request,
    body: ArriveeSaisie,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Remplace mes réponses. Rien n'est transféré : le conseil syndical vérifie."""
    if arrivee_declaree.enregistrer(session, user, body):
        avertir_le_conseil(session, user)
    session.commit()
    session.refresh(user)
    return lire_la_mienne(session, user)
