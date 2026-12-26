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
from app.utils.entete_courriel import AUTEUR_SUPPRIME, DEBUT_DE_L_ENTETE
from app.utils.recuperer import ou_rien
from app.utils.reponse_courriel import contenu_de_la_suite, moment_de_la_suite

#: Un message plus court ne se cherche pas dans un autre : « Merci » y est partout.
LONGUEUR_COMPARABLE = 40
#: Un nombre écrit, avec ses séparateurs : « 1,5 », « 15 », « 1 500,00 », « 1/12 ».
_NOMBRE = re.compile(r"\d+(?: \d{3}(?!\d))*(?:[.,/]\d+)*")
#: Ce qu'un client ajoute à une adresse, un lien, une image de signature.
_AJOUTS = re.compile(r"<(?:mailto:|https?://)[^<>\s]*>|\[cid:[^\[\]\s]*\]", re.I)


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


def _sans_nom(entete: str) -> bool:
    """L'en-tête d'un message dont l'auteur a supprimé son compte (`entete_courriel`)."""
    return entete.startswith(_comparable(AUTEUR_SUPPRIME))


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

    Un compte supprimé n'est plus nommé dans l'en-tête (#4137) : à la même minute, le même
    texte, assez long, suffit alors — sans quoi le message reviendrait au fil, nom compris.
    """
    if not _date_sure(envoye_le):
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
        meme_auteur = reconnu or entete == autre_entete
        sans_nom = _sans_nom(entete) or _sans_nom(autre_entete)
        if (meme_auteur and corps == autre) or (
            (meme_auteur or sans_nom) and len(corps) >= LONGUEUR_COMPARABLE and corps in autre
        ):
            return porteur
    return None


def _mots(texte: str) -> str:
    """Le texte reçu réduit à ce qui ne change pas d'un client de messagerie à l'autre : ses
    lettres et ses nombres. « 1,5 » n'est pas « 15 », ni « 1/12 » « 11/2 » ; le lien ajouté
    à une adresse et l'image d'une signature ne comptent pas."""

    def nombre(trouve: re.Match) -> str:
        return f" nb{re.sub('[.,/]', 'sep', trouve[0].replace(' ', ''))}nb "

    a_plat = " ".join(_AJOUTS.sub(" ", texte or "").split())
    return texte_normalise(_NOMBRE.sub(nombre, a_plat))


def deja_au_dossier(session: Session, ticket: Ticket, m: MessageDuFil) -> str | None:
    """Le premier tri d'un transfert, sur le texte REÇU, avant l'assistant : pourquoi
    `ticket` a déjà ce message — même minute, mêmes mots, mêmes nombres (#3998) —, ou None.

    🔴 On ne regardait pas la date : la marque, ou les 200 premiers caractères, suffisait.
    Une relance dans les mêmes mots, un devis corrigé de « 1,5 » en « 15 » étaient écartés.
    Un None laisse la main à `suite_jumelle`, sur le texte mis en forme.

    L'auteur se lit dans la marque (son adresse). Sans marque, le texte entier, à la même
    minute, suffit : une réponse directe et un transfert nomment souvent le même auteur
    autrement.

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
        return "sans suite la première fois"
    if _recopie_a_la_main(session, ticket, m.texte):
        return "copie à la main"
    if not _date_sure(m.envoye_le):
        return None
    if meme_minute(ticket.cree_le, m.envoye_le):
        decrit = _lire(ticket.description)[1]
        #  La description a pu être récrite depuis : la marque dit que c'est ce message.
        if sans_suite and not _nombre_corrige(m.texte, decrit):
            return "marque"
        if _contient(decrit, m.texte):
            return "texte"
    suite = suite_du_message(session, ticket, m)
    if suite is None:
        return None
    return "marque" if suite.id in {marque.evolution_id for marque in marques} else "texte"


def _date_sure(envoye_le: datetime | None) -> bool:
    """Absente ou future, la Suite porte la date de la RELÈVE : deux relances de jours
    différents, relevées ensemble, auraient la même minute."""
    return envoye_le is not None and moment_de_la_suite(envoye_le) == envoye_le


def _recu(suite: TicketEvolution) -> str:
    return _sans_citation(suite.contenu_origine or "") or _lire(suite.contenu)[1]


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
    """`autre` porte-t-il tout `texte`, assez long pour s'y chercher ?"""
    mots = _mots(texte)
    return len(texte_normalise(texte)) >= LONGUEUR_COMPARABLE and mots in _mots(autre)


def _decrit_peut_etre(session: Session, marque: MessageVerse) -> bool:
    versement = ou_rien(session, VersementCourriel, marque.versement_id)
    return versement is not None and versement.affaire_creee


def _nombre_corrige(texte: str, autre: str) -> bool:
    """« 1,5 » ici et « 15 » là : les mêmes chiffres, pas le même nombre. L'empreinte ne
    les sépare pas ; le reste du texte affiché peut différer, l'assistant l'a repris."""
    ici, la = (set(re.findall(r"nb(\d+(?:sep\d+)*)nb", _mots(t))) for t in (texte, autre))
    chiffres = {n.replace("sep", "") for n in ici - la}
    return any(n.replace("sep", "") in chiffres for n in la - ici)


def cle_du_message(m: MessageDuFil) -> tuple:
    """Deux messages d'un même fil sont le même quand tout concorde, à la minute près :
    cité, il perd ses secondes."""
    minute = m.envoye_le and m.envoye_le.replace(second=0, microsecond=0)
    return (m.adresse or m.nom).lower(), minute, _mots(m.texte)


def suite_du_message(session: Session, ticket: Ticket, m: MessageDuFil) -> TicketEvolution | None:
    """La Suite que ce message est devenu, à SA date, par sa marque ou par son texte reçu :
    une relance dans les mêmes mots, un montant corrigé ont la leur, et chacune reçoit ses
    propres pièces."""
    marquees = _suites_marquees(session, ticket, {empreinte(m)})
    suites = _suites_de_la_minute(session, ticket, moment_de_la_suite(m.envoye_le))
    siennes = [
        s
        for s in suites
        if (s.id in marquees and not _nombre_corrige(m.texte, _recu(s)))
        or _contient(_recu(s), m.texte)
    ]
    return siennes[-1] if siennes else None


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


def sans_jumelles(session: Session, ticket, prets: list) -> tuple[list, list]:
    """Des messages `(message, mise en forme)` d'un transfert, ceux que le fil n'AFFICHE
    pas encore, et ceux qu'il affiche déjà, avec la raison (`deja_au_dossier`).

    Le message reconnu reçoit sa marque, vers la Suite en place : ses pièces l'y
    rejoignent (`joindre_au_transfert`), et le transfert suivant le reconnaît sans
    l'assistant. Elle porte le versement de cette Suite, pour la suivre s'il se défait.

    Celui que la DESCRIPTION affiche n'en reçoit pas : une marque sans Suite compte
    pour toujours (#2536), et suivrait une réaffectation dans un dossier qui
    n'afficherait plus le message. Ses pièces ont une Suite à elles.
    """
    restants, marques, deja = [], [], []
    for m, mis in prets:
        quand = moment_de_la_suite(m.envoye_le)
        contenu = contenu_de_la_suite(m.expediteur, m.nom, quand, mis.contenu)
        jumelle = suite_jumelle(session, ticket, contenu, m.envoye_le)
        if jumelle is None:
            restants.append((m, mis))
            continue
        deja.append((m, "même affichage"))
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
