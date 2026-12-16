"""Le registre servi par `GET /flux` pour une affaire épinglée (#3653).

Le pendant HTTP de `test_registre_fil.py`, qui tient la table de vérité sans base. Le cas
signalé à l'écran le 16/12/2026 : une affaire urgente ET épinglée, qui a reçu une suite,
ne paraissait ni en « Urgences » (l'urgence cesse à la première suite) ni au bandeau
« Épinglé » (seule l'actualité y allait). Elle y va désormais ; close, elle retourne au fil.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import RoleUtilisateur, TicketEvolution
from tests.aides_http import client_http
from tests.aides_suivi import affaire_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`


def _registre(moteur, ident: int) -> str:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fil = http.get("/flux").json()
    (carte,) = [c for c in fil["items"] if (c.get("meta") or {}).get("ticket_id") == ident]
    return carte["registre"]


def _commenter(moteur, ident: int) -> None:
    with Session(moteur) as s:
        s.add(TicketEvolution(ticket_id=ident, type="commentaire", contenu="<p>Relancé.</p>"))
        s.commit()


def test_une_affaire_epinglee_et_suivie_va_au_bandeau_epingle(moteur):
    ident = affaire_ouverte(moteur, "Badges à vérifier", priorite="haute", epingle=True)
    _commenter(moteur, ident)

    assert _registre(moteur, ident) == "epingle"


def test_urgente_sans_suite_elle_reste_en_urgences(moteur):
    ident = affaire_ouverte(moteur, "Badges à vérifier", priorite="haute", epingle=True)

    assert _registre(moteur, ident) == "urgent"


def test_close_elle_retourne_au_fil(moteur):
    ident = affaire_ouverte(moteur, "Badges vérifiés", epingle=True, statut="résolu")
    _commenter(moteur, ident)

    assert _registre(moteur, ident) == "fil"
