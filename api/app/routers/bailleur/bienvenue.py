"""Le conseil accueille un nouveau locataire : le message de bienvenue, une fois (#3935).

La règle — une fois par personne, le texte, l'auteur — vit dans `utils/bienvenue_locataire`.
Ici, la route et ce qui part : le fil toujours, le groupe WhatsApp seulement si le conseil
l'a coché, par la porte de toute actualité (`tickets/actualite.diffuser_actualite`).
"""

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import LocationBail, Utilisateur
from app.routers.tickets.actualite import diffuser_actualite
from app.schemas_communs import CorpsRecu
from app.utils.bienvenue_locataire import accueillir
from app.utils.diffusion import config_diffusion
from app.utils.journal_securite import journaliser_securite
from app.utils.liens import LIEN_CONSIGNES
from app.utils.recuperer import ou_404

router = APIRouter()


class BienvenueIn(CorpsRecu):
    #  Décoché par défaut : le groupe est lu par toute la résidence (arbitrage n° 99).
    partager_whatsapp: bool = False


class BienvenueOut(BaseModel):
    #: L'actualité publiée au fil.
    ticket_id: int
    #: Le message part au groupe ; faux s'il n'était pas demandé, ou si la diffusion est éteinte.
    whatsapp: bool


@router.post("/arrivants/{bail_id}/bienvenue", response_model=BienvenueOut, status_code=201)
def publier_bienvenue(
    bail_id: int,
    data: BienvenueIn,
    background_tasks: BackgroundTasks,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : publier le message de bienvenue du locataire — une fois par personne."""
    annonce = accueillir(session, ou_404(session, LocationBail, bail_id, "Bail"), user)
    #  L'annonce d'un locataire inscrit porte SON nom : qui l'a publiée ne se lit qu'ici.
    journaliser_securite("bienvenue_publiee", acteur_id=user.id, detail=f"bail {bail_id}")
    session.commit()
    session.refresh(annonce)
    au_groupe = data.partager_whatsapp and config_diffusion(session) is not None
    if au_groupe:
        #  Le groupe lit déjà tout le message : le lien mène aux consignes qu'il cite (#3969).
        diffuser_actualite(
            session,
            annonce,
            user,
            background_tasks,
            whatsapp=True,
            page_whatsapp=LIEN_CONSIGNES,
        )
    return BienvenueOut(ticket_id=annonce.id, whatsapp=au_groupe)
