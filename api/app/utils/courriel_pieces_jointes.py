"""Les pièces jointes d'un courriel versé dans une affaire (31/10/2026, #2388).

Jusque-là, la relève de la boîte des affaires ne gardait que le TEXTE : le devis
ou la photo qu'un syndic joignait à sa réponse restait dans la boîte, et le
conseil devait l'aller chercher pour le téléverser à la main.

## Trois temps, comme le reste de la relève

1. **`trier(message)`** — pur, sans base ni disque, et **sans ouvrir une image** :
   quelles parties sont candidates, lesquelles s'écartent par leur type. Il est
   appelé à la lecture du message, AVANT de savoir qui écrit.
2. **`retenir(tri)`** — seulement pour un message AUTORISÉ (`joindre`) : mesure
   les images pour écarter la signature, hors du process de l'API
   (`images.dimensions`), puis applique le plafond de `MAX_PIECES`. 🔴 Jusqu'à
   #2396, la mesure se faisait au tri : tout expéditeur, anonyme compris,
   atteignait l'analyse d'en-tête des décodeurs d'images.
   🔒 `test_courriel_pieces_jointes.py` (un tiers n'atteint aucun décodeur).
3. **`verser(...)`** — n'écrit que si le message est versé : chaque pièce passe
   par la porte unique du téléversement (`fichiers.enregistrer_fichier_recu`,
   `images.enregistrer_image_recue`), avec la famille `document` ou `image` —
   types, plafond et signature du contenu, exactement comme au formulaire.
   Les URLs vont dans `TicketEvolution.fichiers_urls` : une pièce se lit donc par
   qui lit la suite (`visibility/fichiers.PORTEURS`).

## Ce qui n'est pas une pièce

(La règle s'écrit dans `courriel_signature`, ses constantes avec elle.)

- **La signature du message** : un logo, une icône de réseau social, un pixel de
  suivi — des images de moins de `COTE_MIN_SIGNATURE` pixels de côté, qu'elles
  soient jointes ou intégrées au corps (`Content-ID`). Une photo intégrée par
  l'iPhone ou Mail est grande, et elle reste une pièce : c'est la taille qui
  tranche, pas la façon dont le client l'a jointe.
  🔴 Le plus grand côté ne suffit pas (#2515, 04/11/2026) : le BANDEAU d'une
  signature Outlook (« La gestion immobilière… », 501 × 146 px) est entré dans
  une affaire. Une image intégrée au corps est aussi une signature quand son
  petit côté est sous `COTE_MIN_BANDEAU`, ou quand le HTML l'AFFICHE en petit
  (`<img src="cid:…" height="93">`) — un logo en haute définition s'affiche à
  la taille d'un logo, quelle que soit la sienne. « Intégrée » se lit au
  `Content-ID` ou à la disposition `inline` (Mail d'Apple n'en pose pas d'autre,
  10/11/2026), et une image intégrée de moins de `COTE_MIN_INTEGREE` pixels de
  côté est un logo. Les fichiers de signature
  électronique et les cartes de visite (`TYPES_DE_SIGNATURE`) aussi. Tout cela
  s'écarte EN SILENCE : le signaler ferait du bruit à chaque message.
- **Un type que les familles n'acceptent pas** (archive, exécutable, invitation…) :
  écarté, et la suite le DIT, nom et raison.
- **Au-delà de `MAX_PIECES`** : les premières sont gardées, les suivantes
  écartées, et le conseil est prévenu (`courriel_boite`).

## Où vont les pièces d'un TRANSFERT

Dans la Suite du message transféré — le plus récent du fil, celui dont le
courriel porte les pièces —, et non dans une Suite à part signée de qui
transfère : « Pièces jointes transmises par courriel » laissait croire que le
texte manquait (#2515). Le message est-il déjà versé (on transfère à nouveau
celui qui porte le PV) ? Sa pièce rejoint sa Suite, le texte n'est pas doublé.

(Une pièce ANNONCÉE que le courriel ne porte pas : `courriel_piece_annoncee`.)

Un même fichier joint deux fois (le logo d'un fil cité, un envoi doublé) ne
compte qu'une fois : les pièces se dédoublonnent par empreinte.
Et une pièce IDENTIQUE à une pièce que le fil de l'affaire porte déjà n'y entre
pas une seconde fois (demandé le 04/11/2026, #2515) : l'empreinte des octets
reçus est notée sur la trace du fichier (`FichierRecu.empreinte`), puisqu'une
image est réencodée à l'écriture.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from app.utils.courriel_decodage import _parties, _texte
from app.utils.courriel_piece_annoncee import (
    dire_les_pieces_absentes,
    lever_la_mention,
    meme_minute,
)
from app.utils.destinataires import gestionnaire_ou_premier_admin
from app.utils.courriel_signature import (
    _cid,
    _de_signature,
    _image_de_signature,
    _integree,
    _tailles_affichees,
)
from app.utils.fichiers import famille_du_fichier, type_annonce

#: Le nombre de pièces versées pour un message (demandé le 31/10/2026).
MAX_PIECES = 10

MOTIF_TYPE = "type de fichier non accepté"
MOTIF_AU_DELA = f"au-delà de {MAX_PIECES} pièces jointes"


@dataclass(frozen=True)
class Piece:
    nom: str
    type: str
    famille: str  # « image » ou « document »
    octets: bytes = field(repr=False)
    #: Intégrée au corps (`Content-ID`), et non jointe : un logo de signature l'est.
    integree: bool = False
    #: SHA-256 des octets reçus : une pièce déjà dans l'affaire n'y entre pas deux fois.
    empreinte: str = ""
    #: La taille d'AFFICHAGE que le HTML déclare (largeur, hauteur), en pixels —
    #: None pour un côté non déclaré, et pour une image que le corps ne montre pas.
    affichee: tuple[int | None, int | None] | None = None


@dataclass(frozen=True)
class Ecart:
    nom: str
    motif: str


@dataclass
class Tri:
    pieces: list[Piece] = field(default_factory=list)
    ecarts: list[Ecart] = field(default_factory=list)

    @property
    def au_dela(self) -> list[Ecart]:
        return [e for e in self.ecarts if e.motif == MOTIF_AU_DELA]


def _nom(partie, rang: int) -> str:
    """Le nom affiché d'une pièce — jamais un saut de ligne ni un chemin."""
    nom = _texte(partie.get_filename() or "") or f"piece-{rang}"
    return re.sub(r"[\r\n\t/\\]", "_", nom).strip()[:120] or f"piece-{rang}"


def _est_le_corps(partie) -> bool:
    """La partie texte ou HTML qui EST le message, et non une pièce jointe."""
    return (
        partie.get_content_type() in ("text/plain", "text/html")
        and not partie.get_filename()
        and partie.get_content_disposition() != "attachment"
    )


def trier(message) -> Tri:
    """Les pièces candidates du message, dans l'ordre où il les porte.

    Sans écriture, et sans ouvrir aucune image : ce qui se lit ici l'est pour
    TOUT expéditeur. Le plafond et la signature d'image se jugent à `retenir`.
    """
    tri = Tri()
    vues: set[str] = set()
    propres, _joints = _parties(message)
    affichees = _tailles_affichees(propres)
    for rang, partie in enumerate(propres, start=1):
        if _est_le_corps(partie) or partie.get_content_maintype() == "multipart":
            continue
        octets = partie.get_payload(decode=True) or b""
        if not octets:
            continue
        empreinte = hashlib.sha256(octets).hexdigest()
        if empreinte in vues:
            continue
        vues.add(empreinte)
        type_, nom = partie.get_content_type(), _nom(partie, rang)
        if _de_signature(type_):
            continue
        famille = famille_du_fichier(type_, nom)
        if famille is None:
            tri.ecarts.append(Ecart(nom, MOTIF_TYPE))
        else:
            cid = _cid(partie.get("Content-ID", ""))
            tri.pieces.append(
                Piece(
                    nom,
                    type_annonce(type_, nom, famille),
                    famille,
                    octets,
                    integree=_integree(partie, cid),
                    empreinte=empreinte,
                    affichee=affichees.get(cid) if cid else None,
                )
            )
    return tri


def _mesurable(piece: Piece) -> bool:
    """L'image passe les règles de sa famille (type, plafond, signature du contenu).

    Elle n'est mesurée qu'à cette condition : un décodeur ne lit jamais un
    fichier qui ment sur ce qu'il est. Celle qui échoue reste candidate, et la
    porte du versement la refuse en le disant.
    """
    from fastapi import HTTPException

    from app.utils.fichiers import verifier_fichier_recu

    try:
        verifier_fichier_recu(piece.octets, piece.nom, piece.type, "image")
    except HTTPException:
        return False
    return True


def retenir(tri: Tri) -> Tri:
    """Les pièces à verser : sans les images de signature, `MAX_PIECES` au plus.

    🔴 N'est appelée que pour un message AUTORISÉ : c'est ici que les images
    s'ouvrent — toutes dans un même enfant, hors du process de l'API.
    """
    from app.utils.images import dimensions

    images = [p for p in tri.pieces if p.famille == "image" and _mesurable(p)]
    tailles = dict(zip(map(id, images), dimensions([p.octets for p in images]), strict=True))
    retenu = Tri(ecarts=list(tri.ecarts))
    for piece in tri.pieces:
        if piece.famille == "image" and _image_de_signature(piece, tailles.get(id(piece))):
            continue
        if len(retenu.pieces) >= MAX_PIECES:
            retenu.ecarts.append(Ecart(piece.nom, MOTIF_AU_DELA))
        else:
            retenu.pieces.append(piece)
    return retenu


def _noter_empreinte(session, url: str, empreinte: str) -> None:
    """L'empreinte des octets REÇUS, sur la trace que la porte vient de poser."""
    from sqlmodel import select

    from app.models.fichiers_recus import FichierRecu
    from app.utils.stockage import cle_de_url

    trace = session.exec(select(FichierRecu).where(FichierRecu.cle == cle_de_url(url))).first()
    if trace is not None and empreinte:
        trace.empreinte = empreinte
        session.add(trace)


def _empreintes(session, urls) -> dict[str, str]:
    """L'empreinte notée de chaque fichier, par URL. Une pièce versée avant #2515 n'en a
    pas : elle ne se reconnaît pas."""
    from sqlmodel import select

    from app.models.fichiers_recus import FichierRecu
    from app.utils.stockage import cle_de_url

    cles = {u: cle_de_url(u) for u in urls}
    connues = dict(
        session.exec(
            select(FichierRecu.cle, FichierRecu.empreinte).where(
                FichierRecu.cle.in_(set(cles.values()) - {None}),
                FichierRecu.empreinte.is_not(None),
            )
        ).all()
    )
    return {u: connues[cle] for u, cle in cles.items() if cle in connues}


def _deja_dans_l_affaire(session, ticket) -> set[str]:
    """Les empreintes des pièces que le fil de l'affaire porte déjà (#2515)."""
    from sqlmodel import select

    from app.models.core import TicketEvolution
    from app.utils.photos import parse_photos

    listes = session.exec(
        select(TicketEvolution.fichiers_urls).where(TicketEvolution.ticket_id == ticket.id)
    ).all()
    urls = {u for liste in listes for u in parse_photos(liste)}
    return set(_empreintes(session, urls).values())


def pieces_neuves(session, suite, ticket) -> list[str]:
    """Les pièces de `suite` que le fil de `ticket` n'a pas (`versement_transfert`)."""
    from app.utils.photos import parse_photos

    urls = parse_photos(suite.fichiers_urls)
    empreintes, deja = _empreintes(session, urls), _deja_dans_l_affaire(session, ticket)
    return [u for u in urls if empreintes.get(u) not in deja]


def ajouter_pieces(suite, urls: list[str]) -> None:
    from app.utils.photos import parse_photos, photos_json

    suite.fichiers_urls = photos_json(parse_photos(suite.fichiers_urls) + urls)


def verser(session, tri: Tri, auteur) -> tuple[list[str], list[Ecart]]:
    """Écrit les pièces retenues. Rend leurs URLs, et TOUS les écarts.

    Une pièce que la famille refuse (trop lourde, contenu qui ne correspond pas à
    son type) rejoint les écarts avec la raison de la porte, et les autres
    passent : un fichier refusé ne fait pas perdre la réponse.
    """
    from fastapi import HTTPException

    from app.utils.fichiers import enregistrer_fichier_recu
    from app.utils.images import enregistrer_image_recue
    from app.utils.stockage import stockage

    urls: list[str] = []
    ecarts = list(tri.ecarts)
    for piece in tri.pieces:
        try:
            if piece.famille == "image":
                url = enregistrer_image_recue(
                    piece.octets, piece.nom, piece.type, "fichiers", user=auteur, session=session
                )
            else:
                nom = enregistrer_fichier_recu(
                    piece.octets,
                    piece.nom,
                    piece.type,
                    "document",
                    "fichiers",
                    user=auteur,
                    session=session,
                )
                url = stockage().url(f"fichiers/{nom}")
        except HTTPException as exc:
            ecarts.append(Ecart(piece.nom, str(exc.detail).rstrip(".")))
            continue
        _noter_empreinte(session, url, piece.empreinte)
        urls.append(url)
    return urls, ecarts


#: Pourquoi la pièce d'un correspondant sans compte n'est pas reprise (#2554).
_SANS_DEPOSANT = "aucun administrateur du site pour la recevoir, elle reste dans la boîte"

#: Le texte d'une suite qui ne porte QUE des pièces (un transfert, un envoi sans mot).
PIECES_SEULES = "Pièces jointes transmises par courriel."


def joindre(
    session,
    ticket,
    auteur,
    suite,
    tri: Tri | None,
    *,
    expediteur: str,
    envoye_le,
    annonces=None,
    syndic=None,
):
    """Verse les pièces du message dans `suite` — ou dans une suite à elles.

    Rend la suite à écrire, ou None s'il n'y a rien à ajouter au fil. Une suite
    neuve n'est créée que si au moins une pièce a été reprise : un message sans
    mot dont toutes les pièces sont écartées n'apporte rien au fil.

    Sans pièce reprise, les Suites qui en ANNONCENT une le disent : `annonces`,
    par défaut `suite` seule (un transfert en passe toutes celles qu'il a versées).

    Sans compte, `syndic` est le membre du cabinet qui a répondu (#2554).
    """
    annonces = [suite] if annonces is None else annonces
    if tri is None or not (tri.pieces or tri.ecarts):
        dire_les_pieces_absentes(annonces)
        return suite
    #  Une pièce IDENTIQUE déjà dans l'affaire n'y entre pas deux fois (demandé le
    #  04/11/2026) : le rejeu d'un message, un devis rejoint à chaque réponse.
    deja = _deja_dans_l_affaire(session, ticket)
    nouvelles = [p for p in tri.pieces if p.empreinte not in deja]
    redites = [p for p in tri.pieces if p.empreinte in deja]
    tri = retenir(Tri(pieces=nouvelles, ecarts=tri.ecarts))
    #  Le syndic sans compte (#2554) : ses pièces se notent sous un administrateur —
    #  ce n'est pas une signature, la Suite qui les cite aussitôt dit « Le syndic ».
    deposant = auteur or gestionnaire_ou_premier_admin(session)
    if deposant is None:  # aucun administrateur : les pièces restent dans la boîte
        tri = Tri(ecarts=[*tri.ecarts, *(Ecart(p.nom, _SANS_DEPOSANT) for p in tri.pieces)])
    urls, ecarts = verser(session, tri, deposant)
    if not urls and not redites:
        dire_les_pieces_absentes(annonces)
    if suite is None:
        if not urls:
            return None
        suite = _suite_des_pieces(ticket, auteur, expediteur, envoye_le, syndic=syndic)
    if urls:
        ajouter_pieces(suite, urls)
    #  Le message revient avec SA pièce, jointe, et rien n'en manque : la mention tombe.
    #  La date le dit : une relance dans les mêmes mots, un autre jour, vient ici aussi.
    revenu = envoye_le is not None and meme_minute(suite.cree_le, envoye_le)
    if revenu and not ecarts and any(not p.integree for p in (*tri.pieces, *redites)):
        lever_la_mention(suite)
    suite.contenu = (suite.contenu or "") + mention_des_ecarts(ecarts)
    if tri.au_dela:
        _prevenir_le_conseil(session, ticket, expediteur, len(tri.au_dela))
    return suite


def joindre_au_transfert(session, ticket, qui, tri: Tri | None, message, versement) -> int:
    """Verse les pièces d'un transfert dans la Suite de `message` — le message
    transféré, le plus récent du fil. Rend le nombre de pièces versées.

    Cette Suite vient d'être écrite, ou l'avait été par un transfert précédent
    (`MessageVerse.evolution_id`) : on transfère à nouveau le message qui porte le
    PV, et le PV rejoint son texte (#2515). Sans Suite — le message DÉCRIT
    l'affaire créée, ou il a été écarté —, les pièces ont une Suite à elles.
    """
    from sqlmodel import select

    from app.models.core import TicketEvolution
    from app.models.courriel import MessageVerse
    from app.utils.courriel_fil import empreinte
    from app.utils.photos import parse_photos

    marque = session.exec(
        select(MessageVerse)
        .where(MessageVerse.ticket_id == ticket.id, MessageVerse.empreinte == empreinte(message))
        .order_by(MessageVerse.id.desc())
    ).first()
    cible = (
        session.get(TicketEvolution, marque.evolution_id)
        if marque and marque.evolution_id
        else None
    )
    versees = (
        session.exec(
            select(TicketEvolution).where(TicketEvolution.versement_id == versement.id)
        ).all()
        if versement is not None
        else []
    )
    avant = len(parse_photos(cible.fichiers_urls)) if cible is not None else 0
    suite = joindre(
        session,
        ticket,
        qui,
        cible,
        tri,
        expediteur=message.expediteur,
        envoye_le=message.envoye_le,
        annonces=versees,
    )
    if suite is None:
        return 0
    session.add(suite)
    return len(parse_photos(suite.fichiers_urls)) - (avant if suite is cible else 0)


def _suite_des_pieces(ticket, auteur, expediteur: str, envoye_le, *, syndic=None):
    from app.models.core import TicketEvolution
    from app.utils.noms import QUALITE_SYNDIC, nom_affiche
    from app.utils.reponse_courriel import contenu_de_la_suite, moment_de_la_suite

    quand = moment_de_la_suite(envoye_le)
    qui = auteur or syndic
    return TicketEvolution(
        ticket_id=ticket.id,
        type="commentaire",
        contenu=contenu_de_la_suite(
            expediteur, nom_affiche(qui.prenom, qui.nom), quand, PIECES_SEULES
        ),
        auteur_id=auteur.id if auteur else None,
        auteur_qualite=None if auteur else QUALITE_SYNDIC,
        cree_le=quand,
    )


def _prevenir_le_conseil(session, ticket, expediteur: str, combien: int) -> None:
    """Au-delà de `MAX_PIECES`, le conseil sait que des pièces attendent dans la boîte."""
    from app.utils.cloche import sonner_systeme
    from app.utils.destinataires import membres_cs_ou_admin
    from app.utils.liens import lien_ticket

    for membre in membres_cs_ou_admin(session):
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=membre.id,
            type="ticket_update",
            titre=f"Pièces jointes non reprises sur le ticket #{ticket.numero}",
            corps=(
                f"Un message de « {expediteur} » portait plus de {MAX_PIECES} pièces "
                f"jointes : les {MAX_PIECES} premières sont dans le fil, {combien} autre(s) "
                "restent consultables dans la boîte de réception."
            ),
            lien=lien_ticket(ticket.id),
        )


def mention_des_ecarts(ecarts: list[Ecart]) -> str:
    """Le paragraphe HTML que la suite ajoute quand des pièces n'ont pas été reprises.

    🔴 ÉCHAPPÉ : le nom d'une pièce est écrit par l'expéditeur, et le contenu
    d'une suite est du HTML (`reponse_courriel.contenu_de_la_suite`).
    """
    from html import escape

    if not ecarts:
        return ""
    liste = " ; ".join(f"{e.nom} ({e.motif})" for e in ecarts)
    return f"<p><em>Pièce(s) jointe(s) non reprise(s) : {escape(liste, quote=False)}.</em></p>"
