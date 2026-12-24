"""Un même message, recopié autrement d'un courriel à l'autre — les formes relevées (#3988).

Partagé par `test_courriel_meme_message`, ses voisins (#3989) et `test_courriel_relance_perdue` (#3998) ;
`assistant` est une FIXTURE : un fichier de tests l'IMPORTE pour que pytest la trouve.
Noms, adresses et textes inventés (`standards/14`).
"""

from __future__ import annotations

from email.message import EmailMessage
from types import SimpleNamespace

import pytest
from sqlmodel import select

from app.models.core import Ticket
from app.utils import courriel_pieces_jointes as pj
from app.utils import llm
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE
from app.utils.photos import parse_photos
from tests.aides_courriel import (
    _AUTH_OK,
    _RELEVE,
    _entetes_transfert,
    _evolutions,
    image_png,
)

ULYSSE = "Ulysse Fictif <ulysse.fictif@exemple.test>"
UTILE = "Bonsoir,\n\nLa boîte à outils est verte\n\nÀ bientôt"
SIGNATURE = "Ulysse FICTIF\nService des essais\n1, place du Test"
MAIL = "Mail : ulysse.fictif@exemple.test"
LIEN = f"{MAIL} <mailto:ulysse.fictif@exemple.test>"

#: (le message au premier transfert, le même au second).
FORMES = {
    "lien de la signature": (
        f"{UTILE}\n\n{SIGNATURE}\n{MAIL}\nSite : exemple.test",
        f"{UTILE}\n \n{SIGNATURE}\n{LIEN}\nSite : exemple.test <http://exemple.test/>",
    ),
    "image de la signature": (
        f"{UTILE}\n\n{SIGNATURE}\n[cid:image001.jpg@01DD]<https://exemple.test/>\n{MAIL}",
        f"{UTILE}\n\n{SIGNATURE}\n <https://exemple.test/>\t\n{MAIL}",
    ),
    "bandeau avant le texte": (
        UTILE,
        "Certaines personnes ne reçoivent pas souvent de e-mail de cette adresse. "
        f"Pourquoi c'est important <https://exemple.test/aide>\n{UTILE}",
    ),
    "ligne « Répondre à »": (f"Répondre à {ULYSSE}\n\n\n{UTILE}", UTILE),
}


@pytest.fixture()
def assistant(monkeypatch):
    """Un assistant qui rend le texte utile, sans ce qui l'entoure — comme le vrai."""

    async def faux(_session, *, message, **_):
        textes = sorted(
            (UTILE, PLUS_LONG, ANNONCE, *AUTRES, *DEVIS, *EMBOITES), key=len, reverse=True
        )
        utile = next((u for u in textes if u in message), "")
        return SimpleNamespace(texte=utile)

    monkeypatch.setattr(llm, "demander", faux)


AUTRES = (
    "Le ballon est rouge.",
    "Les trois girafes du jardin d'essai portent un chapeau de paille bleu.",
    "D'accord.",
    "Non.",
    "Le devis est de 1,5 k€.",
    "Le devis est de 15 k€.",
)
#: Deux messages proches mais DIFFÉRENTS, assez longs pour se chercher l'un dans l'autre :
#: les mêmes lettres et les mêmes chiffres, à une virgule près.
DEVIS = (
    "Le devis de la fontaine du jardin d'essai est de 1,5 k€ hors taxes.",
    "Le devis de la fontaine du jardin d'essai est de 15 k€ hors taxes.",
)
#: Le premier contient le second en entier.
EMBOITES = (f"{AUTRES[1]} Un hérisson les suit.", AUTRES[1])
ANNONCE = "Vous trouverez ci-joint le plan du jardin d'essai, à relire avant lundi."
#: Contient « D'accord. » et, lettre à lettre, « non » (« annonce »).
PLUS_LONG = "D'accord. Je vous annonce une girafe de plus au jardin d'essai."


def corps(ticket, texte, *, de=ULYSSE, heure="10:20", objet="outils"):
    """Le courriel transféré — vers `ticket` par son numéro, ou sans repère (`None`)."""
    repere = f"{ticket.numero}\n\n" if ticket is not None else ""
    return (
        f"{repere}Début du message réexpédié :\n\n"
        f"De: {de}\nObjet: RE: {objet}\nDate: 12 septembre 2026 à {heure}\n\n{texte}\n"
    )


def message_recu(texte=UTILE, *, de=ULYSSE, piece: str | None = "jointe") -> EmailMessage:
    """Le courriel lui-même, et sa pièce : `jointe`, `integree` au corps comme une image
    de signature, d'un type `refusee`, les `deux` (jointe et refusée), ou aucune (`None`)."""
    m = EmailMessage()
    m["From"], m["Subject"] = de, "Re: outils"
    m.set_content(texte)
    if piece in ("refusee", "deux"):
        m.add_attachment(b"MZ", maintype="application", subtype="x-msdownload", filename="plan.exe")
    if piece in ("jointe", "integree", "deux"):
        m.add_attachment(
            image_png(1600, 1200),
            maintype="image",
            subtype="png",
            filename="plan.png",
            disposition="inline" if piece == "integree" else "attachment",
        )
    return m


def pieces_du_message(piece: str = "jointe"):
    return pj.trier(message_recu(piece=piece))


def transferer(monde, texte, piece=None):
    session, _ticket, _syndic, cs, objet = monde
    decision = traiter(
        session,
        _entetes_transfert(cs.email, f"TR: RE: {objet}"),
        texte,
        _RELEVE,
        authentification=_AUTH_OK,
        pieces=pieces_du_message(piece) if piece else None,
    )
    session.commit()
    return decision


def pieces_par_suite(session, ticket) -> list[int]:
    """Le nombre de pièces de chaque Suite, dans l'ordre."""
    return [len(parse_photos(e.fichiers_urls)) for e in _evolutions(session, ticket)]


def cree_par(monde, texte, **autrement) -> Ticket:
    """Le dossier que CE transfert a créé."""
    session, _ticket, _syndic, cs, _objet = monde
    assert transferer(monde, corps(None, texte, **autrement)) == ACCEPTE
    return session.exec(
        select(Ticket).where(Ticket.auteur_id == cs.id).order_by(Ticket.id.desc())
    ).first()
