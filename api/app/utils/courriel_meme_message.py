"""Ce message est-il DÉJÀ écrit dans l'affaire, recopié autrement ? (#3988, 23/12/2026)

## Le constat

Un fil transféré une seconde fois a doublé des messages déjà au fil : même auteur,
même minute, même texte affiché. `courriel_transfert` comparait le texte BRUT —
par son empreinte, puis par son début —, or le même message ne se recopie pas
deux fois pareil : « adresse <mailto:adresse> » ou « [cid:image…] » dans la
signature, bandeau d'Outlook ou « Répondre à … » avant le texte. Et la réponse
reçue directement ne comparait rien.

## La règle : ce qui s'AFFICHERAIT est déjà affiché

On compare après la mise en forme, signature retirée : même auteur, même minute, et
le texte à écrire est celui d'une Suite en place, ou s'y trouve en entier. Aucun
client n'est nommé : ce qu'il ajoute autour du texte ne compte pas.

🔴 **Dans le doute, le doublon reste** : un message en double se supprime, un message
écarté à tort est perdu. D'où le sens de la comparaison — un message qui en dit PLUS
que la Suite en place entre toujours —, l'égalité exigée d'un texte court — « non » se
lit dans « annonce » —, et une comparaison qui garde la ponctuation : « 1,5 » n'est pas
« 15 ». Un message sans date d'envoi sûre ne se compare pas. Le 08/11/2026, le syndic a écrit deux messages différents à
la même minute : l'auteur et la minute seuls en auraient perdu un.

Une Suite supprimée ne compte plus (#2536) : on lit les Suites en place, pas les marques.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.models.core import TicketEvolution
from app.models.courriel import MessageVerse
from app.utils.courriel_decodage import _html_en_texte
from app.utils.courriel_fil import empreinte
from app.utils.reponse_courriel import contenu_de_la_suite, moment_de_la_suite

#: Un message plus court ne se cherche pas dans un autre : « Merci » y est partout.
LONGUEUR_COMPARABLE = 40


def _comparable(texte: str) -> str:
    """Le texte tel qu'il se lit, aux espaces et à la casse près."""
    return " ".join(texte.split()).casefold()


def _lire(contenu: str | None) -> tuple[str, str]:
    """(« Mail reçu de X le … », le texte affiché), comparables, du contenu d'une Suite.

    Les paragraphes en italique sont ceux du CODE : cet en-tête, et les mentions de
    pièces (`reponse_courriel`, `courriel_pieces_jointes`). « , transféré par Y » ne
    dit pas qui a écrit : il ne compte pas.
    """
    paragraphes = (contenu or "").split("</p>")
    entete = _html_en_texte(paragraphes[0]).rpartition(", transféré par ")
    corps = "</p>".join(p for p in paragraphes if not p.startswith("<p><em>"))
    return _comparable(entete[0] or entete[2]), _comparable(_html_en_texte(corps))


def suite_jumelle(
    session: Session, ticket_id: int, contenu: str, envoye_le: datetime | None
) -> TicketEvolution | None:
    """La Suite en place qui affiche déjà ce que `contenu`, envoyé à cette date, afficherait."""
    #  Date absente ou future : la Suite porte celle de la RELÈVE, et deux relances de
    #  jours différents relevées ensemble auraient la même minute.
    if envoye_le is None or moment_de_la_suite(envoye_le) != envoye_le:
        return None
    entete, corps = _lire(contenu)
    if not corps:
        return None
    minute = envoye_le.replace(second=0, microsecond=0)
    suites = session.exec(
        select(TicketEvolution)
        .where(
            TicketEvolution.ticket_id == ticket_id,
            TicketEvolution.cree_le >= minute,
            TicketEvolution.cree_le < minute + timedelta(minutes=1),
        )
        .order_by(TicketEvolution.id)
    ).all()
    for suite in suites:
        autre_entete, autre = _lire(suite.contenu)
        if entete == autre_entete and (
            corps == autre or (len(corps) >= LONGUEUR_COMPARABLE and corps in autre)
        ):
            return suite
    return None


def sans_jumelles(session: Session, ticket, prets: list) -> tuple[list, int]:
    """Des messages `(message, mise en forme)` d'un transfert, ceux que le fil n'AFFICHE
    pas encore, et combien il en affiche déjà.

    Le message reconnu reçoit sa marque, vers la Suite en place : ses pièces l'y
    rejoignent (`joindre_au_transfert`), et le transfert suivant le reconnaît sans
    l'assistant. Elle porte le versement de cette Suite, pour la suivre s'il se défait.
    """
    restants, marques = [], []
    for m, mis in prets:
        quand = moment_de_la_suite(m.envoye_le)
        contenu = contenu_de_la_suite(m.expediteur, m.nom, quand, mis.contenu)
        jumelle = suite_jumelle(session, ticket.id, contenu, m.envoye_le)
        if jumelle is None:
            restants.append((m, mis))
            continue
        marques.append(
            MessageVerse(
                ticket_id=ticket.id,
                empreinte=empreinte(m),
                versement_id=jumelle.versement_id,
                evolution_id=jumelle.id,
            )
        )
    session.add_all(marques)
    return restants, len(marques)


__all__ = ["LONGUEUR_COMPARABLE", "sans_jumelles", "suite_jumelle"]
