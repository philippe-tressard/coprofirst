"""Les réponses à la mesure d'audience, lues par l'administration (#4257).

Un préfixe français : un segment anglais ne s'ajoute plus (`test_nommage_francais.py`).
"""

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.auth.deps import require_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.telemetry_schemas import ComptageAnonyme, ReponsesMesure
from app.utils import horloge, mesure_anonyme, telemetrie_compte
from app.utils.langue import langue_de_la_requete

router = APIRouter(prefix="/mesure-audience", tags=["mesure-audience"])


@router.get("/reponses", response_model=ReponsesMesure)
def reponses(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Qui accepte et qui refuse la mesure d'audience — quelle que soit la portée consultée."""
    return telemetrie_compte.reponses(session)


@router.get("/anonymes", response_model=ComptageAnonyme)
def anonymes(
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Les visites comptées sans nom depuis 30 jours, sous le seuil d'affichage."""
    depuis = horloge.aujourd_hui() - timedelta(days=30)
    return mesure_anonyme.synthese(session, depuis, langue_de_la_requete(request))
