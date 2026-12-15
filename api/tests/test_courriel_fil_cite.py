"""Une RÉPONSE directe qui cite le fil d'une affaire (#3590, 14/12/2026).

Un membre du conseil répond au fil, l'adresse des affaires en copie ; sa réponse
cite le message d'un copropriétaire qui, lui, n'avait pas écrit à cette adresse.
Seul le texte du membre du conseil entrait : le message cité était perdu.

Le classement à la main du même message est éprouvé dans
`test_courriel_a_classer.py`. Noms et adresses fictifs (`standards/14`).
"""

from __future__ import annotations

from datetime import datetime

from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE
from tests.aides_courriel import (  # noqa: F401 — `scene` et `monde` sont des fixtures
    _AUTH_OK,
    _evolutions,
    monde,
    scene,
)

_ENVOYE = datetime(2026, 12, 14, 16, 5)

_CITE = (
    "> Le 14 déc. 2026 à 16:58, Paul Morel <paul.morel@exemple.test> a écrit :\n"
    "> \n"
    "> Je laisse le conseil donner les suites à cette réinitialisation.\n"
    "> \n"
    ">> Le 14 déc. 2026 à 15:40, CoproFirst <noreply@5hostachy.fr> a écrit :\n"
    ">> \n"
    ">> Une suite a été ajoutée à l'affaire.\n"
)


def _repondre(session, ticket, de, texte):
    entetes = {
        "From": de,
        "To": "affaire@5hostachy.fr",
        "Subject": f"Re: Affaire #{ticket.numero} — Badges",
    }
    return traiter(session, entetes, texte, _ENVOYE, authentification=_AUTH_OK)


def test_la_reponse_du_conseil_verse_le_message_qu_elle_cite(monde):
    session, ticket, _syndic, cs, _objet = monde
    texte = f"Pouvez-vous lancer la réinitialisation des badges ?\n\n{_CITE}"
    assert _repondre(session, ticket, cs.email, texte) == ACCEPTE
    cite, reponse = _evolutions(session, ticket)
    assert "Paul Morel" in cite.contenu and "donner les suites" in cite.contenu
    assert "réinitialisation des badges" in reponse.contenu
    assert all("Une suite a été ajoutée" not in e.contenu for e in (cite, reponse))
    #  Chacun à sa date d'envoi : 16:58 à Paris pour le message cité, 17:05 pour la réponse.
    assert cite.cree_le == datetime(2026, 12, 14, 15, 58)
    assert reponse.cree_le == datetime(2026, 12, 14, 16, 5)
    #  Le même courriel reçu deux fois ne double rien.
    _repondre(session, ticket, cs.email, texte)
    assert len(_evolutions(session, ticket)) == 2


def test_la_reponse_du_syndic_n_apporte_que_son_propre_texte(monde):
    """Verser ce qu'un correspondant cite, c'est écrire au fil au nom d'un autre :
    seul le conseil le fait, comme pour un transfert."""
    session, ticket, syndic, _cs, _objet = monde
    assert _repondre(session, ticket, syndic.email, f"Nous lançons l'ordre.\n\n{_CITE}") == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert "Nous lançons l'ordre." in suite.contenu and "Paul Morel" not in suite.contenu


def test_une_reponse_du_conseil_qui_ne_cite_que_le_site_reste_ordinaire(monde):
    session, ticket, _syndic, cs, _objet = monde
    texte = (
        "Toujours bloqué.\n\n"
        "> Le 14 déc. 2026 à 15:40, CoproFirst <noreply@5hostachy.fr> a écrit :\n"
        "> \n> Une suite a été ajoutée à l'affaire.\n"
    )
    assert _repondre(session, ticket, cs.email, texte) == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert "Toujours bloqué." in suite.contenu and suite.versement_id is None
