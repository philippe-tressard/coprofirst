"""📅 La date de fin d'un dossier clos depuis « À confirmer » (#4298).

« À confirmer » : on ne sait pas encore si les travaux ont été faits. La clôture qui en
sort prend par défaut le jour de la mise à confirmer ; le conseil peut dire aujourd'hui,
ou un autre jour entre l'ouverture et aujourd'hui. Hors de cette sortie, rien ne se
choisit : un dossier se clôt à l'instant.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from fastapi import HTTPException

from app.models.tickets import STATUTS_TICKET_CLOS, StatutTicket, Ticket
from app.utils import horloge
from app.utils.dates_fr import date_longue
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.valeurs import valeur

A_CONFIRMER = StatutTicket.a_confirmer.value


def mise_a_confirmer_le(ticket: Ticket) -> datetime:
    """L'instant de la mise à confirmer ; la création pour un dossier né ainsi."""
    return ticket.a_confirmer_le or ticket.cree_le


def _instant(ticket: Ticket, jour: date) -> datetime:
    """Le `jour` choisi, en instant qui reste entre l'ouverture et maintenant."""
    maintenant = horloge.maintenant()
    if jour == horloge.aujourd_hui():
        return maintenant
    depuis = mise_a_confirmer_le(ticket)
    if jour == horloge.jour_civil(depuis):
        return depuis
    midi = horloge.debut_du_jour_utc(jour) + timedelta(hours=12)
    return min(max(midi, ticket.cree_le), maintenant)


def dater_l_etat(
    ticket: Ticket, statut_avant: Any, instant: datetime, jour: Optional[date] = None
) -> Optional[str]:
    """Date ce que le changement d'état qui vient d'être posé emporte.

    Se joue APRÈS `ticket.statut = …` et la pose de `ferme_le` à `instant`. Rend la ligne
    à écrire à l'Historique quand la date de fin n'est pas celle du geste.
    """
    avant, apres = str(valeur(statut_avant)), str(valeur(ticket.statut))
    sortie = avant == A_CONFIRMER and apres in STATUTS_TICKET_CLOS
    if jour is not None:
        if not sortie:
            raise HTTPException(422, "La date de fin se choisit en sortant de « À confirmer »")
        if not horloge.jour_civil(ticket.cree_le) <= jour <= horloge.aujourd_hui():
            raise HTTPException(422, "La date de fin se situe entre l'ouverture et aujourd'hui")
    if apres == A_CONFIRMER and avant != A_CONFIRMER:
        ticket.a_confirmer_le = instant
    if not sortie:
        return None
    ticket.ferme_le = _instant(ticket, jour) if jour is not None else mise_a_confirmer_le(ticket)
    return f"Date de fin : {date_longue(horloge.jour_civil(ticket.ferme_le), LANGUE_PAR_DEFAUT)}"


__all__ = ["dater_l_etat", "mise_a_confirmer_le"]
