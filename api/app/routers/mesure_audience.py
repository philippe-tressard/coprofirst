"""Les réponses à la mesure d'audience, lues par l'administration (#4257).

Un préfixe français : un segment anglais ne s'ajoute plus (`test_nommage_francais.py`).
"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.auth.deps import require_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.telemetry_schemas import ReponsesMesure
from app.utils import telemetrie_compte

router = APIRouter(prefix="/mesure-audience", tags=["mesure-audience"])


@router.get("/reponses", response_model=ReponsesMesure)
def reponses(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Qui accepte et qui refuse la mesure d'audience — quelle que soit la portée consultée."""
    return telemetrie_compte.reponses(session)
