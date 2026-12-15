"""Qui une RÉPONSE dans la discussion d'une affaire prévient — les participants.

## Le défaut (15/12/2026)

Un membre du conseil ouvre une affaire pour consulter les résidents d'un parking ;
un résident répond. Le conseil est prévenu. Le conseil lui répond… et personne ne
l'est : `add_message` ne prévenait que **l'auteur de l'affaire** — ici le conseiller
qui écrivait —, et le résident qui avait posé la question n'apprenait jamais qu'on
lui avait répondu. Le geste existait, son destinataire non.

## La règle, arbitrée le 15/12/2026 : les participants

Un message public sur une affaire prévient :

* **l'auteur de l'affaire** ;
* **chaque compte qui a écrit un message public** dans sa discussion ;
* **le conseil et l'administration**, quand celui qui écrit n'en est pas — la règle
  d'avant, inchangée (`membres_cs_ou_admin`) ;

moins celui qui écrit, une fois chacun. Une **note interne** ne prévient personne et
ne fait de personne un participant : son texte ne se lit que du conseil.

Deux filtres, posés À L'ENVOI et non à l'écriture du message :

* **qui ne lit plus l'affaire** (`ticket_visible`) n'en reçoit rien — un résident
  qui a déménagé, une affaire passée réservée au conseil ;
* **qui a masqué celui qui écrit** (#2861) n'en reçoit rien : il a demandé à ne plus
  le lire, une alerte le lui ferait lire quand même.

Les suites (`add_evolution`) ne passent pas par ici : elles préviennent l'auteur
seul, par `_notifier_auteur`, et c'est hors de ce lot.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from app.models.core import MessageTicket, Ticket, Utilisateur
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.masquage import auteurs_masques
from app.utils.recuperer import precharger
from app.utils.visibility import ticket_visible


def ids_des_participants(session: Session, ticket: Ticket) -> set[int]:
    """L'auteur de l'affaire et ceux qui ont écrit un message PUBLIC dans sa discussion."""
    ecrivains = session.exec(
        select(MessageTicket.auteur_id).where(
            MessageTicket.ticket_id == ticket.id,
            MessageTicket.interne == False,  # noqa: E712  (colonne SQL)
        )
    ).all()
    ids = {i for i in ecrivains if i is not None}
    if ticket.auteur_id is not None:
        ids.add(ticket.auteur_id)
    return ids


def a_prevenir_d_un_message(
    session: Session, ticket: Ticket, ecrivain: Utilisateur, *, ecrivain_modere: bool
) -> list[Utilisateur]:
    """Les comptes à prévenir d'un message public de `ecrivain`, rangés par id.

    `ecrivain_modere` : celui qui écrit est du conseil ou de l'administration — dit
    par la route (`est_moderateur`), jamais redérivé ici.
    """
    ids = ids_des_participants(session, ticket)
    if not ecrivain_modere:
        ids |= {m.id for m in membres_cs_ou_admin(session) if m.id is not None}
    ids.discard(ecrivain.id)
    #  Garder la liste rendue : la session ne retient ses lignes que faiblement.
    comptes = {c.id: c for c in precharger(session, Utilisateur, ids)}
    gardes: list[Utilisateur] = []
    for i in sorted(ids):
        compte: Optional[Utilisateur] = comptes.get(i)
        if compte is None or not compte.actif:
            continue
        if not ticket_visible(ticket, compte):
            continue
        if ecrivain.id in auteurs_masques(session, compte):
            continue
        gardes.append(compte)
    return gardes


__all__ = ["a_prevenir_d_un_message", "ids_des_participants"]
