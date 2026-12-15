"""Une RÉPONSE directe qui cite le fil d'une affaire (#3590, 14/12/2026).

Un membre du conseil répond au fil, l'adresse des affaires en copie ; sa réponse
cite le message d'un copropriétaire qui, lui, n'avait pas écrit à cette adresse.
Seul le texte du membre du conseil entrait : le message cité était perdu.

Le classement à la main du même message est éprouvé dans
`test_courriel_a_classer.py`. Noms et adresses fictifs (`standards/14`).
"""

from __future__ import annotations

from datetime import datetime

from app.models.core import TicketEvolution
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE
from app.utils.noms import nom_affiche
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
    #  Sans nom dans le `From:`, la Suite nomme le compte, comme avant (pas l'adresse).
    assert nom_affiche(cs.prenom, cs.nom) in reponse.contenu and cs.email not in reponse.contenu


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


# ── Sur une affaire qui porte déjà son fil ────────────────────────────────────


def _suite(session, ticket, auteur, contenu, origine=None):
    session.add(
        TicketEvolution(
            ticket_id=ticket.id,
            type="commentaire",
            contenu=contenu,
            contenu_origine=origine,
            auteur_id=auteur.id,
        )
    )
    session.commit()


def test_repondre_a_un_message_deja_au_fil_reste_une_reponse(monde):
    """Ni versement ni « transfert versé » : le cas de tous les jours."""
    session, ticket, syndic, cs, _objet = monde
    _suite(session, ticket, syndic, "<p>Nous lançons un ordre de service à l'électricien.</p>")
    texte = (
        "Merci, tenez-nous informés.\n\n"
        f"> Le 14 déc. 2026 à 10:05, Gestion Syndic <{syndic.email}> a écrit :\n"
        "> \n> Nous lançons un ordre de service à l'électricien.\n"
    )
    assert _repondre(session, ticket, cs.email, texte) == ACCEPTE
    _avant, reponse = _evolutions(session, ticket)
    assert "tenez-nous informés" in reponse.contenu and reponse.versement_id is None


def test_un_message_cite_court_ne_se_double_pas(monde):
    """Trop court pour être reconnu dans le fil : il ne déclenche rien."""
    session, ticket, syndic, cs, _objet = monde
    _suite(session, ticket, syndic, "<p>Nous passons jeudi.</p>")
    texte = (
        "Parfait, le gardien ouvrira.\n\n"
        f"> Le 14 déc. 2026 à 10:05, Gestion Syndic <{syndic.email}> a écrit :\n"
        "> \n> Nous passons jeudi.\n"
    )
    _repondre(session, ticket, cs.email, texte)
    assert sum("Nous passons jeudi" in e.contenu for e in _evolutions(session, ticket)) == 1


def test_un_message_garde_dans_le_texte_d_origine_d_une_suite_y_entre_quand_meme(monde):
    """🔴 Le cas réel : la réponse classée le 14/12 gardait, telle que reçue, le
    message qu'elle citait. Lu comme « déjà dans l'affaire », il n'y serait jamais
    entré, même transféré de nouveau."""
    session, ticket, _syndic, cs, _objet = monde
    _suite(
        session,
        ticket,
        cs,
        "<p>Pouvez-vous lancer la réinitialisation des badges ?</p>",
        origine=f"Pouvez-vous lancer la réinitialisation des badges ?\n\n{_CITE}",
    )
    _repondre(session, ticket, cs.email, f"Je relance : qui s'en charge ?\n\n{_CITE}")
    assert any("donner les suites" in e.contenu for e in _evolutions(session, ticket))
