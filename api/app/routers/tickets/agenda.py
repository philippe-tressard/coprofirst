"""Ajouter une affaire datée à son agenda (#3164) — le fichier `.ics` et les champs servis.

Deux routes, une règle de lecture — celle de l'affaire (`ticket_visible`, comme
`GET /tickets/{id}`) — et une porte de composition, `utils/rendez_vous` : ce module ne
fait que les brancher.

- `GET /tickets/{id}/agenda` : le rendez-vous et les liens des agendas en ligne. L'écran
  du site en tire ses liens ; les apps iOS et Android, leur rendez-vous natif.
- `GET /tickets/{id}/agenda.ics` : le fichier, servi `inline` — Safari sur iPhone et Mac
  l'ouvre dans Calendrier ; ailleurs, le navigateur le télécharge et l'agenda par défaut
  l'ouvre. `no-store` : il porte le texte d'une affaire lue derrière la session.

404 quand l'affaire n'a pas de rendez-vous à proposer (non datée, passée, close, annulée) :
l'écran ne propose alors rien (`agenda_propose`, servi avec l'affaire).
"""

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlmodel import Session

from app.auth.appartenance import exiger_objet_autorise
from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Ticket, Utilisateur
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.recuperer import present_ou_404
from app.utils.rendez_vous import (
    AgendaServi,
    RendezVousAgenda,
    agenda_servi,
    en_ics,
    rendez_vous_de,
)
from app.utils.visibility import ticket_visible

router = APIRouter()

#: Le 404 d'une affaire sans rendez-vous à proposer.
SANS_RENDEZ_VOUS = "Cette affaire n'a pas de rendez-vous à venir"


def _rendez_vous(session: Session, ticket: Ticket) -> RendezVousAgenda:
    return present_ou_404(rendez_vous_de(session, ticket), SANS_RENDEZ_VOUS)


@router.get("/{ticket_id}/agenda", response_model=AgendaServi)
def agenda_de_l_affaire(
    ticket_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    #  La lecture, écrite DANS la route : `test_diffusion_reservee_cs` la cherche là (#1164).
    ticket = exiger_objet_autorise(session, Ticket, ticket_id, "Ticket", user, ticket_visible)
    return agenda_servi(_rendez_vous(session, ticket))


@router.get("/{ticket_id}/agenda.ics", response_class=Response)
def agenda_ics_de_l_affaire(
    ticket_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    ticket = exiger_objet_autorise(session, Ticket, ticket_id, "Ticket", user, ticket_visible)
    rdv = _rendez_vous(session, ticket)
    return Response(
        content=en_ics(rdv),
        media_type="text/calendar; charset=utf-8",
        headers={
            **en_tete_fichier(f"affaire-{ticket_id}.ics", mode="inline"),
            "Cache-Control": "private, no-store",
        },
    )
