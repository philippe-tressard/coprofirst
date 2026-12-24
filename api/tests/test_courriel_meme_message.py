"""Le même message, recopié autrement d'un transfert à l'autre, n'entre qu'une fois (#3988).

23/12/2026 : quatre messages étaient en double dans quatre affaires. La signature,
un bandeau du client ou une ligne « Répondre à » changeait leur texte brut, seul
comparé. Une forme relevée = un cas ; noms et adresses fictifs (`standards/14`).
"""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
from types import SimpleNamespace

import pytest

from app.models.core import StatutTicket
from app.utils import courriel_pieces_jointes as pj
from app.utils import llm
from app.utils import versement_transfert as versements
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from tests.aides_courriel import (  # noqa: F401 — `monde` et `scene` sont des fixtures
    _AUTH_OK,
    _entetes_transfert,
    _evolutions,
    _transferer,
    image_png,
    monde,
    scene,
)

_ULYSSE = "Ulysse Fictif <ulysse.fictif@exemple.test>"
_UTILE = "Bonsoir,\n\nLa boîte à outils est verte\n\nÀ bientôt"
_SIGNATURE = "Ulysse FICTIF\nService des essais\n1, place du Test"
_MAIL = "Mail : ulysse.fictif@exemple.test"
_LIEN = f"{_MAIL} <mailto:ulysse.fictif@exemple.test>"

#: (le message au premier transfert, le même au second).
_FORMES = {
    "lien de la signature": (
        f"{_UTILE}\n\n{_SIGNATURE}\n{_MAIL}\nSite : exemple.test",
        f"{_UTILE}\n \n{_SIGNATURE}\n{_LIEN}\nSite : exemple.test <http://exemple.test/>",
    ),
    "image de la signature": (
        f"{_UTILE}\n\n{_SIGNATURE}\n[cid:image001.jpg@01DD]<https://exemple.test/>\n{_MAIL}",
        f"{_UTILE}\n\n{_SIGNATURE}\n <https://exemple.test/>\t\n{_MAIL}",
    ),
    "bandeau avant le texte": (
        _UTILE,
        "Certaines personnes ne reçoivent pas souvent de e-mail de cette adresse. "
        f"Pourquoi c'est important <https://exemple.test/aide>\n{_UTILE}",
    ),
    "ligne « Répondre à »": (f"Répondre à {_ULYSSE}\n\n\n{_UTILE}", _UTILE),
}


@pytest.fixture()
def assistant(monkeypatch):
    """Un assistant qui rend le texte utile, sans ce qui l'entoure — comme le vrai."""

    async def faux(_session, *, message, **_):
        utile = next((u for u in (_UTILE, _PLUS_LONG, *_AUTRES) if u in message), "")
        return SimpleNamespace(texte=utile)

    monkeypatch.setattr(llm, "demander", faux)


_AUTRES = (
    "Le ballon est rouge.",
    "Les trois girafes du jardin d'essai portent un chapeau de paille bleu.",
    "D'accord.",
    "Non.",
    "Le devis est de 1,5 k€.",
    "Le devis est de 15 k€.",
)
#: Contient « D'accord. » et, lettre à lettre, « non » (« annonce »).
_PLUS_LONG = "D'accord. Je vous annonce une girafe de plus au jardin d'essai."


def _corps(ticket, texte, *, de=_ULYSSE, heure="10:20"):
    return (
        f"{ticket.numero}\n\nDébut du message réexpédié :\n\n"
        f"De: {de}\nObjet: RE: outils\nDate: 12 septembre 2026 à {heure}\n\n{texte}\n"
    )


def _suites_apres(monde, *corps):
    session, ticket, _syndic, cs, objet = monde
    decisions = [_transferer(session, cs, objet, c) for c in corps]
    return decisions, _evolutions(session, ticket)


@pytest.mark.parametrize("forme", _FORMES)
@pytest.mark.parametrize("inverse", [False, True])
def test_le_meme_message_recopie_autrement_n_entre_qu_une_fois(monde, assistant, forme, inverse):
    ticket = monde[1]
    premier, second = reversed(_FORMES[forme]) if inverse else _FORMES[forme]
    decisions, suites = _suites_apres(monde, _corps(ticket, premier), _corps(ticket, second))
    assert decisions == [ACCEPTE, IGNORE]
    assert len(suites) == 1 and "outils est verte" in suites[0].contenu


_ZOE = {"de": "Zoé Inventée <zoe.inventee@exemple.test>"}


@pytest.mark.parametrize(
    ("premier", "second", "autrement"),
    [
        (_AUTRES[0], _AUTRES[1], {}),  # 08/11/2026 : même auteur, même minute
        (_AUTRES[0], f"{_AUTRES[0]}\n\n{_LIEN}", {"heure": "10:21"}),
        (_AUTRES[2], _AUTRES[2], _ZOE),
        (_AUTRES[2], _PLUS_LONG, {}),  # un texte court contenu dans un plus long
        (_PLUS_LONG, _AUTRES[3], {}),  # « non » se lit dans « annonce »
        (_AUTRES[4], f"{_AUTRES[5]}\n\n{_LIEN}", {}),  # un montant corrigé dans la minute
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
        monde, _corps(ticket, premier), _corps(ticket, second, **autrement)
    )
    assert decisions == [ACCEPTE, ACCEPTE] and len(suites) == 2


def test_une_suite_SUPPRIMEE_ne_compte_plus(monde, assistant):
    session, ticket, *_ = monde
    premier, second = _FORMES["lien de la signature"]
    _decisions, (suite,) = _suites_apres(monde, _corps(ticket, premier))
    session.delete(suite)
    session.commit()
    decisions, suites = _suites_apres(monde, _corps(ticket, second))
    assert decisions == [ACCEPTE] and len(suites) == 1


def test_detacher_ne_laisse_qu_une_marque_au_message_recopie_autrement(monde, assistant):
    """La seconde marque, sans Suite, aurait compté pour toujours (#2536)."""
    session, ticket, _syndic, cs, _objet = monde
    _suites_apres(monde, *(_corps(ticket, t) for t in _FORMES["lien de la signature"]))
    (v,) = versements.versements_de(session, ticket.id)
    session.commit()
    assert len(versements._marques(session, v)) == 2
    versements.detacher(session, v, cs)
    session.commit()
    assert [m.evolution_id for m in versements._marques(session, v)] == [None]


def _pieces():
    m = EmailMessage()
    m["From"], m["Subject"] = _ULYSSE, "Re: outils"
    m.set_content(_UTILE)
    m.add_attachment(image_png(1600, 1200), maintype="image", subtype="png", filename="plan.png")
    return pj.trier(m)


def test_la_piece_du_second_transfert_rejoint_la_suite_en_place(monde, assistant):
    """#2515 : on retransfère le message POUR sa pièce — elle ne prend pas une Suite à part."""
    session, ticket, _syndic, cs, objet = monde
    premier, second = _FORMES["lien de la signature"]
    _transferer(session, cs, objet, _corps(ticket, premier))
    entetes = _entetes_transfert(cs.email, f"TR: RE: {objet}")
    decision = traiter(
        session,
        entetes,
        _corps(ticket, second),
        datetime(2026, 9, 29, 12, 0),
        authentification=_AUTH_OK,
        pieces=_pieces(),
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
    premier, second = _FORMES["image de la signature"]
    _suites_apres(monde, _corps(ticket, premier, de=f"Gestion Syndic <{syndic.email}>"))
    ticket.statut = StatutTicket.ouvert  # le conseil l'a rouverte depuis
    session.add(ticket)
    session.commit()

    quand = datetime(2026, 9, 12, 8, 20, 37)  # 10:20:37 à Paris : l'en-tête cité n'a pas la seconde
    assert _repondre(session, ticket, syndic, second, quand) == IGNORE
    assert _repondre(session, ticket, syndic, second, quand, _pieces()) == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert "plan" in (suite.fichiers_urls or "")
    assert ticket.statut == StatutTicket.ouvert, "un message déjà lu ne change plus l'état"


def test_cas_zero_la_meme_relance_un_autre_jour_est_une_reponse_de_plus(monde, assistant):
    session, ticket, syndic, *_ = monde
    for jour in (12, 19):
        quand = datetime(2026, 9, jour, 8, 20)
        assert _repondre(session, ticket, syndic, _AUTRES[1], quand) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2


def test_sans_date_d_envoi_deux_reponses_relevees_ensemble_entrent(monde, assistant):
    """Datées de la relève, elles ont la même minute sans avoir été écrites ensemble."""
    session, ticket, syndic, *_ = monde
    for _ in range(2):
        assert _repondre(session, ticket, syndic, _AUTRES[1], None) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2
