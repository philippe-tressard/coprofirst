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

## Une seule porte (#3989, 24/12/2026)

`suite_jumelle` répond pour la réponse directe, le classement à la main, la
réaffectation, et le transfert une fois passé son premier tri, sur le texte brut
(`courriel_transfert._deja_verse`). Elle lit aussi la description — le message qui
a créé le dossier n'a pas de Suite —, et une Suite venue d'une fusion, que précèdent
« ↪ Venue de … », un état raconté ou « Ouverture de … ».
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timedelta
from email.utils import parseaddr

from sqlmodel import Session, select

from app.models.core import Ticket, TicketEvolution
from app.models.courriel import MessageVerse
from app.utils.courriel_decodage import _html_en_texte, _sans_citation
from app.utils.courriel_fil import MessageDuFil, empreinte
from app.utils.courriel_piece_annoncee import PIECE_ABSENTE, meme_minute
from app.utils.reponse_courriel import (
    DEBUT_DE_L_ENTETE,
    contenu_de_la_suite,
    moment_de_la_suite,
)

#: Un message plus court ne se cherche pas dans un autre : « Merci » y est partout.
LONGUEUR_COMPARABLE = 40


def _comparable(texte: str) -> str:
    """Le texte tel qu'il se lit, aux espaces et à la casse près."""
    return " ".join(texte.split()).casefold()


def _lire(contenu: str | None) -> tuple[str, str]:
    """(« Mail reçu de X le … », le texte affiché ensuite), comparables — vides quand
    le contenu n'est pas celui d'un message reçu.

    L'en-tête se cherche par ce qu'il est, pas en tête : une fusion écrit avant lui.
    Les autres paragraphes en italique sont aussi du CODE (mentions de pièces) : ils
    ne sont pas du message. « , transféré par Y » ne dit pas qui a écrit.
    """
    _avant, debut, message = (contenu or "").partition(DEBUT_DE_L_ENTETE)
    if not debut:
        return "", ""
    premier, *paragraphes = message.split("</p>")
    entete = _html_en_texte(premier).rpartition(", transféré par ")
    corps = "</p>".join(p for p in paragraphes if not p.startswith("<p><em>"))
    return _comparable(entete[0] or entete[2]), _comparable(_html_en_texte(corps))


def suite_jumelle(
    session: Session,
    ticket: Ticket,
    contenu: str | None,
    envoye_le: datetime | None,
    empreintes: Collection[str] = (),
) -> TicketEvolution | Ticket | None:
    """Ce qui affiche déjà, dans `ticket`, ce que `contenu`, envoyé à cette date,
    afficherait : une Suite en place, ou le dossier lui-même si c'est sa description.

    `empreintes` : celles du message (`courriel_fil.empreinte`), qui portent l'ADRESSE de
    son auteur. Un client le nomme « Gestion Syndic », un autre par son seul courriel :
    une Suite marquée de la même adresse est du même auteur, sous un autre nom.
    """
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
            TicketEvolution.ticket_id == ticket.id,
            TicketEvolution.cree_le >= minute,
            TicketEvolution.cree_le < minute + timedelta(minutes=1),
        )
        .order_by(TicketEvolution.id)
    ).all()
    du_meme_auteur = _suites_marquees(session, ticket, empreintes)
    candidats = [(suite, suite.contenu, suite.id in du_meme_auteur) for suite in suites]
    if meme_minute(ticket.cree_le, minute):
        candidats.append((ticket, ticket.description, False))
    for porteur, affiche, reconnu in candidats:
        autre_entete, autre = _lire(affiche)
        if (reconnu or entete == autre_entete) and (
            corps == autre or (len(corps) >= LONGUEUR_COMPARABLE and corps in autre)
        ):
            return porteur
    return None


def _suites_marquees(session: Session, ticket: Ticket, empreintes: Collection[str]) -> set:
    if not empreintes:
        return set()
    return set(
        session.exec(
            select(MessageVerse.evolution_id).where(
                MessageVerse.ticket_id == ticket.id, MessageVerse.empreinte.in_(empreintes)
            )
        ).all()
    )


def empreintes_de(suite: TicketEvolution, expediteur: str) -> set[str]:
    """L'empreinte du message que `suite`, pas encore écrite, porterait par un transfert."""
    adresse = parseaddr(expediteur or "")[1].lower()
    if not adresse:
        return set()
    texte = _sans_citation(suite.contenu_origine or "") or _lire(suite.contenu)[1]
    return {
        empreinte(
            MessageDuFil(nom="", adresse=adresse, envoye_le=suite.cree_le, texte=texte, brut="")
        )
    }


def n_ajoute_rien(suite: TicketEvolution, porteur: TicketEvolution | Ticket) -> bool:
    """Hors du message lui-même, que `suite_jumelle` a comparé, `porteur` dit-il tout ce
    que `suite` dit ? À demander avant de la supprimer : une pièce non reprise, une note
    écrite au-dessus de l'en-tête ou en italique se perdraient avec elle.
    """
    affiche = porteur.description if isinstance(porteur, Ticket) else porteur.contenu
    dits = {_comparable(_html_en_texte(p)) for p in (affiche or "").split("</p>")}
    contenu = (suite.contenu or "").replace(PIECE_ABSENTE, "")
    avant, _debut, message = contenu.partition(DEBUT_DE_L_ENTETE)
    hors_message = [p for p in message.split("</p>")[1:] if p.startswith("<p><em>")]
    return all(
        _comparable(_html_en_texte(p)) in dits for p in (*avant.split("</p>"), *hors_message) if p
    )


def sans_jumelles(session: Session, ticket, prets: list) -> tuple[list, int]:
    """Des messages `(message, mise en forme)` d'un transfert, ceux que le fil n'AFFICHE
    pas encore, et combien il en affiche déjà.

    Le message reconnu reçoit sa marque, vers la Suite en place : ses pièces l'y
    rejoignent (`joindre_au_transfert`), et le transfert suivant le reconnaît sans
    l'assistant. Elle porte le versement de cette Suite, pour la suivre s'il se défait.

    Celui que la DESCRIPTION affiche n'en reçoit pas : une marque sans Suite compte
    pour toujours (#2536), et suivrait une réaffectation dans un dossier qui
    n'afficherait plus le message. Ses pièces ont une Suite à elles.
    """
    restants, marques, deja = [], [], 0
    for m, mis in prets:
        quand = moment_de_la_suite(m.envoye_le)
        contenu = contenu_de_la_suite(m.expediteur, m.nom, quand, mis.contenu)
        jumelle = suite_jumelle(session, ticket, contenu, m.envoye_le)
        if jumelle is None:
            restants.append((m, mis))
            continue
        deja += 1
        if isinstance(jumelle, Ticket):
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
    return restants, deja


__all__ = [
    "LONGUEUR_COMPARABLE",
    "empreintes_de",
    "n_ajoute_rien",
    "sans_jumelles",
    "suite_jumelle",
]
