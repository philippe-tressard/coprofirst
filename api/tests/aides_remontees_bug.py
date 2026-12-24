"""Les aides des tests de la remontée des bugs : une clé d'App jetable, un GitHub simulé,
un dossier Bug suivi.

Lues par `test_remontees_bug.py`, `test_remontees_bug_dialogue.py` et
`test_remontees_bug_reclassement.py`. Aucun appel réseau
ne part : `httpx.MockTransport` répond à la place de GitHub.
"""

from __future__ import annotations

import ast
import base64
import importlib
import pathlib

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from sqlmodel import select

from app.config import get_settings
from app.models.core import Ticket, TicketEvolution
from app.models.remontees import RemonteeBug
from app.utils import horloge
from app.utils.remontees_bug import file, github, sortants
from tests.aides_base import compte


@pytest.fixture()
def cle_rsa(monkeypatch):
    privee = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = privee.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    monkeypatch.setattr(get_settings(), "remontee_github_app_id", "123")
    monkeypatch.setattr(get_settings(), "remontee_github_installation_id", "456")
    monkeypatch.setattr(get_settings(), "remontee_github_cle", base64.b64encode(pem).decode())
    return privee.public_key()


def client_github(reponses: dict[str, httpx.Response], vues: list[httpx.Request]) -> httpx.Client:
    def repondre(requete: httpx.Request) -> httpx.Response:
        vues.append(requete)
        return reponses[requete.url.path]

    return httpx.Client(transport=httpx.MockTransport(repondre))


MAINTENANT = horloge.maintenant()
NUMERO = 42


def commentaire(id_, corps, *, numero=NUMERO, association="OWNER", auteur="editeur"):
    return github.Commentaire(
        id=id_, numero=numero, corps=corps, association=association, auteur=auteur
    )


def question(texte="Sur quel écran ?"):
    return f"<!-- coprofirst:question -->\n{texte}"


class Faux:
    """GitHub, tel que le relais le voit : des commentaires lus, des gestes notés."""

    def __init__(self, commentaires=()):
        self.commentaires = list(commentaires)
        self.commentes: list[tuple[int, str]] = []
        self.clos: list[int] = []
        self.lectures = 0

    def lire(self, depuis):
        self.lectures += 1
        return self.commentaires

    def commenter(self, numero, corps):
        #  Le dialogue écrit des valeurs typées (`sortants`) : le texte posté s'en compose.
        if isinstance(corps, sortants.Sortant):
            corps = sortants.ecrire_sortant(corps)
        self.commentes.append((numero, corps))
        return 900_000 + len(self.commentes)

    def clore(self, numero):
        self.clos.append(numero)

    def gestes(self):
        return dict(lire=self.lire, commenter=self.commenter, clore=self.clore)


def dossier_bug(session):
    """Un dossier Bug et son auteur, sans remontée."""
    auteur = compte(session, prefixe="auteur", nom="Exemple", prenom="Camille")
    ticket = Ticket(
        numero="TK-0007",
        titre="Écran blanc",
        description="<p>Rien.</p>",
        categorie="bug",
        statut="ouvert",
        auteur_id=auteur.id,
    )
    session.add(ticket)
    session.commit()
    return ticket, auteur


@pytest.fixture()
def suivi(session):
    """Un dossier Bug, son auteur, et sa remontée envoyée (ticket n° 42)."""
    ticket, auteur = dossier_bug(session)
    ligne = RemonteeBug(
        ticket_id=ticket.id, statut=file.ENVOYE, numero_ticket=NUMERO, envoye_le=MAINTENANT
    )
    session.add(ligne)
    session.commit()
    return ticket, auteur, ligne


def suites(session, ticket):
    return session.exec(
        select(TicketEvolution)
        .where(TicketEvolution.ticket_id == ticket.id)
        .order_by(TicketEvolution.id)
    ).all()


#: Les scripts du robot de tri (`api/scripts/`), lancés par le workflow du dépôt privé.
SCRIPTS_DU_ROBOT = pathlib.Path(__file__).resolve().parents[1] / "scripts"


def importer_script(monkeypatch, nom: str):
    """Un script d'`api/scripts/`, importé comme un module : il vit hors du paquet `app`."""
    monkeypatch.syspath_prepend(str(SCRIPTS_DU_ROBOT))
    return importlib.import_module(nom)


def appels_print(chemin: pathlib.Path) -> list[str]:
    """Le texte de chaque `print` d'un script du robot : le journal d'Actions se garde
    90 jours, et aucun ne doit lire un texte du signalement ou d'un agent."""
    source = chemin.read_text(encoding="utf-8")
    return [
        ast.get_source_segment(source, n)
        for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print"
    ]
