"""Reclasser son dossier Bug en dossier de la copropriété (#3733, spec §6) — deux routes.

La règle vit dans `utils/remontees_bug/reclassement` ; ce module ne fait que la brancher,
derrière la lecture de l'affaire (`ticket_visible`, comme `GET /tickets/{id}`).

- `GET /tickets/{id}/reclassement` : la proposition à trancher, pour son auteur seul — la
  catégorie, son libellé et la pastille de qui lira le dossier. `null` sinon : l'écran
  n'affiche alors rien.
- `POST /tickets/{id}/reclassement` : la décision. Accepter reclasse le dossier ; refuser le
  clôt. 404 quand rien n'est à trancher — un second clic, une proposition retirée.
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import ConfigDict
from sqlmodel import Session

from app.auth.appartenance import exiger_objet_autorise
from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Ticket, Utilisateur
from app.schemas import TicketRead
from app.schemas_communs import CorpsRecu
from app.utils import horloge
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import present_ou_404
from app.utils.remontees_bug.reclassement import (
    PropositionReclassement,
    accepter,
    en_cours,
    proposition,
    refuser,
)
from app.utils.visibility import ticket_visible

from .commun import ticket_read

router = APIRouter()

#: Le 404 d'un dossier sans proposition à trancher.
SANS_PROPOSITION = "Aucun reclassement n'est proposé pour ce dossier"


class DecisionReclassement(CorpsRecu):
    """`accepter` : vrai reclasse le dossier, faux le garde privé et le clôt."""

    model_config = ConfigDict(extra="forbid")

    accepter: bool


@router.get("/{ticket_id}/reclassement", response_model=Optional[PropositionReclassement])
def proposition_de_reclassement(
    ticket_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    ticket = exiger_objet_autorise(session, Ticket, ticket_id, "Ticket", user, ticket_visible)
    return proposition(session, ticket, user, langue_de_la_requete(request))


@router.post("/{ticket_id}/reclassement", response_model=TicketRead)
def decider_du_reclassement(
    ticket_id: int,
    body: DecisionReclassement,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    ticket = exiger_objet_autorise(session, Ticket, ticket_id, "Ticket", user, ticket_visible)
    ligne = present_ou_404(en_cours(session, ticket, user), SANS_PROPOSITION)
    maintenant = horloge.maintenant()
    if body.accepter:
        accepter(session, ticket, ligne, user, background_tasks, maintenant)
    else:
        refuser(session, ligne, maintenant)
    session.refresh(ticket)
    return ticket_read(ticket, session, user, langue=langue_de_la_requete(request))
