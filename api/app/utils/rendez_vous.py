"""Le RENDEZ-VOUS d'une affaire datée — ce qui part dans l'agenda du résident (#3164).

## Pourquoi (28/11/2026)

Demandé : *« offrir la possibilité d'une affaire de type évènement (avec date) de l'ajouter
à son agenda — par défaut celui de sa plateforme, mais les autres aussi — avec le maximum
d'infos »*. Maquette H retenue sur dix : un menu « Partager » remplace 🔗 sur la carte
d'affaire, et y porte « Ajouter à mon agenda ».

## Une porte, trois sorties

Le rendez-vous se COMPOSE ici une fois (`rendez_vous_de`), puis se rend :

- en fichier iCalendar (`en_ics`, RFC 5545) — l'agenda de l'appareil (Apple, Windows) et
  tout autre agenda ;
- en liens de saisie des agendas en ligne (`liens_en_ligne`) — Google (le défaut d'Android),
  Outlook.com, Microsoft 365, Yahoo ;
- en champs servis (`GET /tickets/{id}/agenda`), que les apps iOS et Android remettent à
  leur agenda natif.

Trois écritures du titre, du lieu ou de la règle de confidentialité auraient divergé à la
première correction : chacune lit `RendezVousAgenda`.

## Les arbitrages de l'utilisateur (28/11/2026)

- 🔴 **Rien ne sort d'une affaire réservée au conseil** (`reservee_au_conseil` — la porte de
  « ni groupe, ni courriel, ni affiche ») : titre, dates et lien, jamais la description. Un
  agenda se synchronise et se partage ; il est hors de la règle de lecture du site.
- **Ni passé, ni clos, ni annulé** : `agenda_propose` dit faux, l'écran ne propose rien et la
  route répond 404.
- **Les agendas en ligne** reçoivent le rendez-vous dans l'ADRESSE de leur page : la
  description y est tronquée à `DESCRIPTION_EN_LIGNE_MAX` — une adresse trop longue est
  refusée, et elle finit dans l'historique du navigateur.

## Ce qui ne part pas

Les photos et pièces jointes : servies derrière la session (`exiger_fichier_lisible`), aucun
agenda ne pourrait les lire. Le lien de l'affaire y mène.

## Les heures

En base : UTC naïf. Écrites en UTC suffixé `Z` — partout, fichier et liens : chaque agenda
les rend dans le fuseau de son lecteur, sans `VTIMEZONE` à maintenir. Une affaire sans `fin`
(ou dont la fin précède le début) dure `DUREE_PAR_DEFAUT` : l'affaire n'a pas de notion de
journée entière, et un rendez-vous de durée nulle disparaît de certaines vues.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from urllib.parse import quote, urlencode, urlsplit

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.copropriete import Copropriete
from app.models.core import Ticket
from app.utils import horloge
from app.utils.annonce_hall import texte_brut
from app.utils.etat_affaire import affaire_close
from app.utils.liens import adresse_du_site, lien_ticket
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.perimetres import parse_json_perimetres, perimetre_badge
from app.utils.visibility import reservee_au_conseil

#: Une affaire datée sans fin : une heure (voir l'en-tête).
DUREE_PAR_DEFAUT = timedelta(hours=1)
#: Ce que la description garde dans l'adresse d'un agenda en ligne (arbitré le 28/11/2026).
DESCRIPTION_EN_LIGNE_MAX = 1000
#: L'identifiant du produit qui écrit le fichier (RFC 5545 §3.7.3).
PRODID = "-//coproFirst//Agenda des dossiers//FR"
#: Une ligne iCalendar se plie au-delà de 75 octets (RFC 5545 §3.1).
LARGEUR_LIGNE = 75


class LiensAgenda(BaseModel):
    """Les pages de saisie des agendas en ligne, préremplies."""

    google: str
    outlook: str
    microsoft365: str
    yahoo: str


class RendezVousAgenda(BaseModel):
    """Ce qui part dans l'agenda. `debut` et `fin` en UTC naïf, comme en base."""

    uid: str
    titre: str
    debut: datetime
    fin: datetime
    lieu: str
    #: Le texte de l'affaire — vide pour une affaire réservée au conseil.
    description: str
    #: L'adresse ABSOLUE de l'affaire : un agenda n'a pas d'origine.
    lien: str


class AgendaServi(RendezVousAgenda):
    """`GET /tickets/{id}/agenda` : le rendez-vous, et ses liens en ligne."""

    liens: LiensAgenda


# ── La règle ──────────────────────────────────────────────────────────────────


def _fin(ticket: Ticket) -> datetime:
    if ticket.fin is not None and ticket.fin > ticket.debut:
        return ticket.fin
    return ticket.debut + DUREE_PAR_DEFAUT


def agenda_propose(ticket: Ticket) -> bool:
    """« Ajouter à mon agenda » a-t-il un sens ? Datée, ni close ni annulée, pas finie."""
    if ticket.debut is None or affaire_close(ticket.statut):
        return False
    return _fin(ticket) > horloge.maintenant()


def _adresse_residence(session: Session) -> str:
    copro = session.exec(select(Copropriete)).first()
    return (copro.adresse or "").strip() if copro else ""


def rendez_vous_de(session: Session, ticket: Ticket) -> RendezVousAgenda | None:
    """Le rendez-vous de l'affaire, ou `None` s'il n'y a rien à ajouter.

    Ne décide pas de la LECTURE : la route l'a fait avant (`ticket_visible`).
    """
    if not agenda_propose(ticket):
        return None
    lien = adresse_du_site().rstrip("/") + lien_ticket(ticket.id)
    lieux = [
        _adresse_residence(session),
        #  Le rendez-vous d'agenda est en français, comme son titre (#3528, hors lot).
        perimetre_badge(parse_json_perimetres(ticket.perimetre_cible), LANGUE_PAR_DEFAUT),
    ]
    return RendezVousAgenda(
        uid=f"affaire-{ticket.id}@{urlsplit(lien).hostname or 'coprofirst'}",
        titre=(ticket.titre or "").strip() or f"Dossier n° {ticket.numero}",
        debut=ticket.debut,
        fin=_fin(ticket),
        lieu=" — ".join(x for x in lieux if x),
        description="" if reservee_au_conseil(ticket) else texte_brut(ticket.description),
        lien=lien,
    )


# ── Le fichier iCalendar ──────────────────────────────────────────────────────


def _instant(dt: datetime) -> str:
    """UTC naïf → `20270114T173000Z` (clé machine, pas un format d'affichage)."""
    return dt.strftime("%Y%m%dT%H%M%SZ")


def _texte(valeur: str) -> str:
    """Une valeur TEXT (RFC 5545 §3.3.11) : `\\`, `;`, `,` échappés, fins de ligne en `\\n`.

    🔴 C'est ce qui empêche un titre d'écrire une PROPRIÉTÉ : « AG\\nATTENDEE:… » resterait,
    sans l'échappement, une ligne `ATTENDEE` du fichier."""
    valeur = valeur.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return valeur.replace("\r\n", "\\n").replace("\r", "\\n").replace("\n", "\\n")


def _plier(ligne: str) -> str:
    """Plie à 75 octets, sans couper un caractère UTF-8 ; la suite commence par une espace."""
    morceaux, courant, taille = [], "", 0
    for car in ligne:
        n = len(car.encode("utf-8"))
        if taille + n > LARGEUR_LIGNE:
            morceaux.append(courant)
            courant, taille = " ", 1
        courant += car
        taille += n
    morceaux.append(courant)
    return "\r\n".join(morceaux)


def _description_complete(rdv: RendezVousAgenda) -> str:
    return f"{rdv.description}\n\n{rdv.lien}" if rdv.description else rdv.lien


def en_ics(rdv: RendezVousAgenda) -> str:
    """Le fichier `.ics` d'un rendez-vous : un VEVENT, en CRLF."""
    lignes = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{_texte(rdv.uid)}",
        f"DTSTAMP:{_instant(horloge.maintenant())}",
        f"DTSTART:{_instant(rdv.debut)}",
        f"DTEND:{_instant(rdv.fin)}",
        f"SUMMARY:{_texte(rdv.titre)}",
    ]
    if rdv.lieu:
        lignes.append(f"LOCATION:{_texte(rdv.lieu)}")
    lignes += [
        f"DESCRIPTION:{_texte(_description_complete(rdv))}",
        #  Une URI, pas un TEXT : ni échappée ni pliée autrement — composée ici, sans saisie.
        f"URL:{rdv.lien}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "".join(_plier(x) + "\r\n" for x in lignes)


# ── Les agendas en ligne ──────────────────────────────────────────────────────


def _description_en_ligne(rdv: RendezVousAgenda) -> str:
    texte = rdv.description
    if len(texte) > DESCRIPTION_EN_LIGNE_MAX:
        texte = texte[:DESCRIPTION_EN_LIGNE_MAX].rstrip() + "…"
    return f"{texte}\n\n{rdv.lien}" if texte else rdv.lien


def _adresse(base: str, champs: dict[str, str]) -> str:
    return f"{base}?{urlencode(champs, quote_via=quote)}"


def _outlook(base: str, rdv: RendezVousAgenda, texte: str) -> str:
    iso = "%Y-%m-%dT%H:%M:%SZ"  # clé machine
    return _adresse(
        base,
        {
            "path": "/calendar/action/compose",
            "rru": "addevent",
            "subject": rdv.titre,
            "startdt": rdv.debut.strftime(iso),
            "enddt": rdv.fin.strftime(iso),
            "location": rdv.lieu,
            "body": texte,
        },
    )


def liens_en_ligne(rdv: RendezVousAgenda) -> LiensAgenda:
    """Les pages de saisie préremplies — titre, dates, lieu, description tronquée, lien."""
    texte = _description_en_ligne(rdv)
    periode = f"{_instant(rdv.debut)}/{_instant(rdv.fin)}"
    return LiensAgenda(
        google=_adresse(
            "https://calendar.google.com/calendar/render",
            {
                "action": "TEMPLATE",
                "text": rdv.titre,
                "dates": periode,
                "location": rdv.lieu,
                "details": texte,
            },
        ),
        outlook=_outlook("https://outlook.live.com/calendar/0/action/compose", rdv, texte),
        microsoft365=_outlook("https://outlook.office.com/calendar/0/action/compose", rdv, texte),
        yahoo=_adresse(
            "https://calendar.yahoo.com/",
            {
                "v": "60",
                "title": rdv.titre,
                "st": _instant(rdv.debut),
                "et": _instant(rdv.fin),
                "in_loc": rdv.lieu,
                "desc": texte,
            },
        ),
    )


def agenda_servi(rdv: RendezVousAgenda) -> AgendaServi:
    return AgendaServi(**rdv.model_dump(), liens=liens_en_ligne(rdv))


__all__ = [
    "AgendaServi",
    "DESCRIPTION_EN_LIGNE_MAX",
    "DUREE_PAR_DEFAUT",
    "LiensAgenda",
    "RendezVousAgenda",
    "agenda_propose",
    "agenda_servi",
    "en_ics",
    "liens_en_ligne",
    "rendez_vous_de",
]
