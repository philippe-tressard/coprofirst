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
(`deja_au_dossier`). Elle lit aussi la description — le message qui
a créé le dossier n'a pas de Suite —, et une Suite venue d'une fusion, que précèdent
« ↪ Venue de … », un état raconté ou « Ouverture de … ».
"""

from __future__ import annotations

import re
from collections.abc import Collection
from datetime import datetime, timedelta
from email.utils import parseaddr

from sqlmodel import Session, select

from app.models.core import Ticket, TicketEvolution
from app.models.courriel import MessageVerse, VersementCourriel
from app.utils.courriel_decodage import _html_en_texte, _sans_citation
from app.utils.courriel_fil import MessageDuFil, empreinte, texte_normalise
from app.utils.courriel_piece_annoncee import PIECE_ABSENTE, meme_minute
from app.utils.recuperer import ou_rien
from app.utils.reponse_courriel import (
    DEBUT_DE_L_ENTETE,
    contenu_de_la_suite,
    moment_de_la_suite,
)

#: Un message plus court ne se cherche pas dans un autre : « Merci » y est partout.
LONGUEUR_COMPARABLE = 40
#: Un nombre écrit, avec ses séparateurs : « 1,5 », « 15 », « 1.500 ».
_NOMBRE = re.compile(r"\d+(?:[.,]\d+)*")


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
    suites = _suites_de_la_minute(session, ticket, envoye_le)
    du_meme_auteur = _suites_marquees(session, ticket, empreintes)
    candidats = [(suite, suite.contenu, suite.id in du_meme_auteur) for suite in suites]
    if meme_minute(ticket.cree_le, envoye_le):
        candidats.append((ticket, ticket.description, False))
    for porteur, affiche, reconnu in candidats:
        autre_entete, autre = _lire(affiche)
        if (reconnu or entete == autre_entete) and (
            corps == autre or (len(corps) >= LONGUEUR_COMPARABLE and corps in autre)
        ):
            return porteur
    return None


def deja_au_dossier(session: Session, ticket: Ticket, m: MessageDuFil) -> bool:
    """Le premier tri d'un transfert, sur le texte REÇU, avant l'assistant : `ticket`
    a-t-il déjà ce message — du même auteur, à la même minute, mot pour mot (#3998) ?

    🔴 On ne regardait pas la date : la marque, ou les 200 premiers caractères, suffisait.
    Une relance dans les mêmes mots, un devis corrigé de « 1,5 » en « 15 » étaient écartés.
    Un non laisse la main à `suite_jumelle`, sur le texte mis en forme.

    Une marque sans Suite est celle d'un message ÉCARTÉ (un merci du conseil) : elle compte
    toujours (#2536). Sauf dans un transfert qui a créé son dossier : ce peut être celle du
    message qui le DÉCRIT, et sa relance n'est pas lui.
    """
    marques = session.exec(
        select(MessageVerse).where(
            MessageVerse.ticket_id == ticket.id, MessageVerse.empreinte == empreinte(m)
        )
    ).all()
    sans_suite = [marque for marque in marques if marque.evolution_id is None]
    if any(not _decrit_peut_etre(session, marque) for marque in sans_suite):
        return True
    if _recopie_a_la_main(session, ticket, m.texte):
        return True
    if m.envoye_le is None or moment_de_la_suite(m.envoye_le) != m.envoye_le:
        return False
    if sans_suite and meme_minute(ticket.cree_le, m.envoye_le):
        #  La description a pu être récrite depuis : la marque dit que c'est ce message.
        return not _nombre_corrige(m.texte, _lire(ticket.description)[1])
    marquees = {marque.evolution_id for marque in marques}
    for suite in _suites_de_la_minute(session, ticket, m.envoye_le):
        recu = _sans_citation(suite.contenu_origine or "") or _lire(suite.contenu)[1]
        if suite.id in marquees and not _nombre_corrige(m.texte, recu):
            return True
        if _contient(recu, m.texte):
            return True
    return False


def _recopie_a_la_main(session: Session, ticket: Ticket, texte: str) -> bool:
    """Le conseil a recopié ce message au dossier, sans « Mail reçu de … le … » (demandé le
    29/09/2026 : il n'est pas doublé). La copie n'a pas de date : le texte ENTIER décide."""
    contenus = session.exec(
        select(TicketEvolution.contenu).where(TicketEvolution.ticket_id == ticket.id)
    ).all()
    return any(
        _contient(_html_en_texte(c), texte)
        for c in (ticket.description, *contenus)
        if c and DEBUT_DE_L_ENTETE not in c
    )


def _contient(autre: str, texte: str) -> bool:
    """`autre` porte-t-il tout `texte`, assez long pour s'y chercher, aux mêmes nombres ?"""
    norme = texte_normalise(texte)
    return (
        len(norme) >= LONGUEUR_COMPARABLE
        and norme in texte_normalise(autre)
        and not _nombre_corrige(texte, autre)
    )


def _decrit_peut_etre(session: Session, marque: MessageVerse) -> bool:
    versement = ou_rien(session, VersementCourriel, marque.versement_id)
    return versement is not None and versement.affaire_creee


def _nombre_corrige(texte: str, autre: str) -> bool:
    """« 1,5 » ici et « 15 » là : les mêmes chiffres, pas le même nombre. Le reste de la
    ponctuation change d'un client de messagerie à l'autre, et ne prouve rien."""
    ici, la = (set(_NOMBRE.findall(t or "")) for t in (texte, autre))
    chiffres = {re.sub("[.,]", "", n) for n in ici - la}
    return any(re.sub("[.,]", "", n) in chiffres for n in la - ici)


def cle_du_message(m: MessageDuFil) -> tuple:
    """Deux messages d'un même fil sont le même quand tout concorde, date comprise."""
    return empreinte(m), m.envoye_le, tuple(_NOMBRE.findall(m.texte))


def suite_du_message(session: Session, ticket: Ticket, m: MessageDuFil) -> TicketEvolution | None:
    """La Suite que ce message transféré est devenu, à SA date : une relance dans les mêmes
    mots a la sienne, et chacune reçoit ses propres pièces."""
    marquees = _suites_marquees(session, ticket, {empreinte(m)})
    quand = moment_de_la_suite(m.envoye_le)
    suites = [s for s in _suites_de_la_minute(session, ticket, quand) if s.id in marquees]
    return suites[-1] if suites else None


def _suites_de_la_minute(session: Session, ticket: Ticket, quand: datetime) -> list:
    minute = quand.replace(second=0, microsecond=0)
    return list(
        session.exec(
            select(TicketEvolution)
            .where(
                TicketEvolution.ticket_id == ticket.id,
                TicketEvolution.cree_le >= minute,
                TicketEvolution.cree_le < minute + timedelta(minutes=1),
            )
            .order_by(TicketEvolution.id)
        ).all()
    )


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
    "cle_du_message",
    "deja_au_dossier",
    "empreintes_de",
    "n_ajoute_rien",
    "sans_jumelles",
    "suite_du_message",
    "suite_jumelle",
]
