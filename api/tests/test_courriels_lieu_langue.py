"""Le lieu d'un courriel dans la langue de l'ENVOI (#3537).

Un courriel se compose avant que sa langue soit connue : la porte des courriels
(`utils/email/langue_envoi`) la choisit au destinataire (`langue_des_envois`), et calcule
au rendu chaque valeur posée par `selon_langue`. Le lieu d'une affaire — au courriel du
syndic et du conseil comme à la relance — et celui d'une affiche de hall s'y placent
comme leur date : seul le repli d'un nœud supprimé de l'arbre en dépend
(« Bât. 99 » → « Block 99 ») ; un lieu de l'arbre reste tel que l'administration l'a écrit.

Le contexte est lu tel que l'envoi le résout (`resoudre(contexte, langue)`), en français
puis en anglais : le français est celui d'avant.
"""

from __future__ import annotations

import json

import pytest

from app.models.core import AnnonceHall, StatutTicket, Ticket, TicketEvolution
from app.routers.annonces_hall_courriels import contexte_annonce_hall
from app.routers.tickets import relance
from app.routers.tickets.courriels import contexte_ticket_syndic
from app.utils.email.langue_envoi import resoudre
from tests.aides_base import compte
from tests.aides_hasard import marque_unique

LANGUES = ("fr", "en")
#: Le repli d'un code de bâtiment que l'arbre ne connaît pas (nœud supprimé).
REPLI = {
    "fr": {"bat:99": "Bât. 99", "bat:98": "Bât. 98"},
    "en": {"bat:99": "Block 99", "bat:98": "Block 98"},
}


def _affaire(session, perimetre: list[str] | None):
    cs = compte(session, prefixe="cs", roles_json="conseil_syndical")
    ticket = Ticket(
        numero=f"TK-{marque_unique(6)}",
        titre="Porte du hall",
        description="…",
        categorie="panne",
        auteur_id=cs.id,
        statut=StatutTicket.ouvert,
        perimetre_cible=json.dumps(perimetre) if perimetre is not None else None,
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket, cs


@pytest.mark.parametrize("langue", LANGUES)
def test_le_courriel_d_une_affaire_dit_ses_lieux_dans_la_langue(session, langue):
    """Le lieu de l'affaire, celui d'une entrée du fil, et celui du commentaire en cours."""
    ticket, cs = _affaire(session, ["bat:99"])
    entree = TicketEvolution(
        ticket_id=ticket.id,
        type="commentaire",
        contenu="On a trouvé d'où vient la fuite.",
        auteur_id=cs.id,
        perimetre_cible=json.dumps(["bat:98"]),
    )
    session.add(entree)
    session.commit()
    ctx = resoudre(
        contexte_ticket_syndic(
            ticket, cs, session, pieces_jointes=[], commentaire="Vu.", evolutions=[entree]
        ),
        langue,
    )
    assert ctx["ticket"]["perimetre"] == REPLI[langue]["bat:99"]
    assert [m["perimetre"] for m in ctx["messages"]] == [REPLI[langue]["bat:98"]]
    assert ctx["commentaire_perimetre"] == REPLI[langue]["bat:98"]


@pytest.mark.parametrize("langue", LANGUES)
def test_la_relance_du_syndic_dit_le_lieu_dans_la_langue(session, langue):
    ticket, _ = _affaire(session, ["bat:99"])
    ligne = resoudre(relance._contexte_ticket(session, ticket), langue)
    assert ligne["perimetre"] == REPLI[langue]["bat:99"]


@pytest.mark.parametrize("langue", LANGUES)
def test_une_affaire_sans_lieu_n_en_dit_aucun(session, langue):
    """`vide=""` : aucune ligne « périmètre », dans aucune langue."""
    ticket, _ = _affaire(session, None)
    assert resoudre(relance._contexte_ticket(session, ticket), langue)["perimetre"] == ""


@pytest.mark.parametrize("langue", LANGUES)
def test_le_courriel_d_une_affiche_de_hall_dit_le_lieu_dans_la_langue(session, langue):
    cs = compte(session, prefixe="cs", roles_json="conseil_syndical")
    affiche = AnnonceHall(
        titre="Gaz coupé", message="<p>x</p>", perimetre_cible=json.dumps(["bat:99"])
    )
    ctx = resoudre(contexte_annonce_hall(affiche, cs), langue)
    assert ctx["annonce"]["perimetre"] == REPLI[langue]["bat:99"]
