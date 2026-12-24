"""Le même message, recopié autrement d'un transfert à l'autre, n'entre qu'une fois (#3988).

23/12/2026 : quatre messages étaient en double dans quatre affaires. La signature,
un bandeau du client ou une ligne « Répondre à » changeait leur texte brut, seul
comparé. Une forme relevée = un cas ; noms et adresses fictifs (`standards/14`).
"""

from __future__ import annotations

from datetime import datetime

import pytest

from app.models.core import StatutTicket
from app.utils import versement_transfert as versements
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from tests.aides_courriel import (  # noqa: F401 — `monde` et `scene` sont des fixtures
    _AUTH_OK,
    _entetes_transfert,
    _evolutions,
    _transferer,
    monde,
    scene,
)
from tests.aides_meme_message import (  # noqa: F401 — `assistant` est une fixture
    AUTRES,
    FORMES,
    LIEN,
    PLUS_LONG,
    assistant,
    corps,
    pieces_du_message,
)


def _suites_apres(monde, *recus):
    session, ticket, _syndic, cs, objet = monde
    decisions = [_transferer(session, cs, objet, c) for c in recus]
    return decisions, _evolutions(session, ticket)


@pytest.mark.parametrize("forme", FORMES)
@pytest.mark.parametrize("inverse", [False, True])
def test_le_meme_message_recopie_autrement_n_entre_qu_une_fois(monde, assistant, forme, inverse):
    ticket = monde[1]
    premier, second = reversed(FORMES[forme]) if inverse else FORMES[forme]
    decisions, suites = _suites_apres(monde, corps(ticket, premier), corps(ticket, second))
    assert decisions == [ACCEPTE, IGNORE]
    assert len(suites) == 1 and "outils est verte" in suites[0].contenu


_ZOE = {"de": "Zoé Inventée <zoe.inventee@exemple.test>"}


@pytest.mark.parametrize(
    ("premier", "second", "autrement"),
    [
        (AUTRES[0], AUTRES[1], {}),  # 08/11/2026 : même auteur, même minute
        (AUTRES[0], f"{AUTRES[0]}\n\n{LIEN}", {"heure": "10:21"}),
        (AUTRES[2], AUTRES[2], _ZOE),
        (AUTRES[2], PLUS_LONG, {}),  # un texte court contenu dans un plus long
        (PLUS_LONG, AUTRES[3], {}),  # « non » se lit dans « annonce »
        (AUTRES[4], f"{AUTRES[5]}\n\n{LIEN}", {}),  # un montant corrigé dans la minute
    ],
    ids=[
        "autre texte",
        "autre minute",
        "même mot d'un autre auteur",
        "le second en dit plus",
        "un texte court ne se cherche pas",
        "la ponctuation compte",
    ],
)
def test_dans_le_doute_le_message_entre(monde, assistant, premier, second, autrement):
    ticket = monde[1]
    decisions, suites = _suites_apres(
        monde, corps(ticket, premier), corps(ticket, second, **autrement)
    )
    assert decisions == [ACCEPTE, ACCEPTE] and len(suites) == 2


def test_une_suite_SUPPRIMEE_ne_compte_plus(monde, assistant):
    session, ticket, *_ = monde
    premier, second = FORMES["lien de la signature"]
    _decisions, (suite,) = _suites_apres(monde, corps(ticket, premier))
    session.delete(suite)
    session.commit()
    decisions, suites = _suites_apres(monde, corps(ticket, second))
    assert decisions == [ACCEPTE] and len(suites) == 1


def test_detacher_ne_laisse_qu_une_marque_au_message_recopie_autrement(monde, assistant):
    """La seconde marque, sans Suite, aurait compté pour toujours (#2536)."""
    session, ticket, _syndic, cs, _objet = monde
    _suites_apres(monde, *(corps(ticket, t) for t in FORMES["bandeau avant le texte"]))
    (v,) = versements.versements_de(session, ticket.id)
    session.commit()
    assert len(versements._marques(session, v)) == 2
    versements.detacher(session, v, cs)
    session.commit()
    assert [m.evolution_id for m in versements._marques(session, v)] == [None]


def test_la_piece_du_second_transfert_rejoint_la_suite_en_place(monde, assistant):
    """#2515 : on retransfère le message POUR sa pièce — elle ne prend pas une Suite à part."""
    session, ticket, _syndic, cs, objet = monde
    premier, second = FORMES["lien de la signature"]
    _transferer(session, cs, objet, corps(ticket, premier))
    entetes = _entetes_transfert(cs.email, f"TR: RE: {objet}")
    decision = traiter(
        session,
        entetes,
        corps(ticket, second),
        datetime(2026, 9, 29, 12, 0),
        authentification=_AUTH_OK,
        pieces=pieces_du_message(),
    )
    (suite,) = _evolutions(session, ticket)
    assert decision == ACCEPTE and "plan" in (suite.fichiers_urls or "")


# ── La réponse reçue directement, après le transfert ──────────────────────────


def _repondre(session, ticket, syndic, texte, quand, pieces=None):
    entetes = {
        "From": f"Gestion Syndic <{syndic.email}>",
        "To": "affaire@5hostachy.fr",
        "Subject": f"Re: Affaire #{ticket.numero}",
    }
    return traiter(session, entetes, texte, quand, authentification=_AUTH_OK, pieces=pieces)


def test_une_reponse_directe_deja_transferee_n_apporte_que_ses_pieces(monde, assistant):
    session, ticket, syndic, *_ = monde
    premier, second = FORMES["image de la signature"]
    _suites_apres(monde, corps(ticket, premier, de=f"Gestion Syndic <{syndic.email}>"))
    ticket.statut = StatutTicket.ouvert  # le conseil l'a rouverte depuis
    session.add(ticket)
    session.commit()

    quand = datetime(2026, 9, 12, 8, 20, 37)  # 10:20:37 à Paris : l'en-tête cité n'a pas la seconde
    assert _repondre(session, ticket, syndic, second, quand) == IGNORE
    assert _repondre(session, ticket, syndic, second, quand, pieces_du_message()) == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert "plan" in (suite.fichiers_urls or "")
    assert ticket.statut == StatutTicket.ouvert, "un message déjà lu ne change plus l'état"


def test_cas_zero_la_meme_relance_un_autre_jour_est_une_reponse_de_plus(monde, assistant):
    session, ticket, syndic, *_ = monde
    for jour in (12, 19):
        quand = datetime(2026, 9, jour, 8, 20)
        assert _repondre(session, ticket, syndic, AUTRES[1], quand) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2


def test_sans_date_d_envoi_deux_reponses_relevees_ensemble_entrent(monde, assistant):
    """Datées de la relève, elles ont la même minute sans avoir été écrites ensemble."""
    session, ticket, syndic, *_ = monde
    for _ in range(2):
        assert _repondre(session, ticket, syndic, AUTRES[1], None) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2
