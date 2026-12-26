"""L'assistant lit des rôles en tête d'un courriel versé, jamais un nom (#4137, 26/12/2026).

Les trois envois (synthèse, résumé, fusion) composent leur vrai message, sur un dossier
dont la description ET le fil portent chacun une ligne « Mail reçu de X, transféré par Y ».
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from app.models.core import TicketEvolution
from app.routers.tickets.commun import STATUT_LABELS
from app.utils import horloge
from app.utils.noms import QUALITE_SYNDIC
from app.utils.reponse_courriel import contenu_de_la_suite
from tests.aides_base import compte
from tests.aides_courriel import _evolutions, scene  # noqa: F401 — `scene` est une fixture

_ENVOI = datetime(2026, 9, 12, 8, 20)
_CORPS = "La girafe de Zoé Sorel est rouge."


def _synthese(session, ticket):
    from app.utils.synthese_affaire.rassemblement import construire_message, metriques_de

    ticket.statut, ticket.ferme_le = "résolu", horloge.maintenant()
    met = metriques_de(session, ticket, ticket.ferme_le)
    return construire_message(session, ticket, met, STATUT_LABELS)


def _resume(session, ticket):
    from app.utils.suivi_affaires.resumes import message_du_releve

    a = SimpleNamespace(
        id=ticket.id,
        numero=ticket.numero,
        libelle_categorie="Panne",
        perimetre="",
        titre=ticket.titre,
        ouverte_le=ticket.cree_le,
        age_jours=1,
        libelle_statut="Ouvert",
        descriptif="le descriptif de l'écran, avec ses noms",
    )
    releve = SimpleNamespace(jour=horloge.aujourd_hui(), affaires=[a])
    return message_du_releve(session, releve)


def _fusion(session, ticket):
    from app.utils.fusion_en_cours_ia import _consigne_et_message

    return _consigne_et_message(session, [ticket])[1]


@pytest.fixture(params=[_synthese, _resume, _fusion], ids=["synthèse", "résumé", "fusion"])
def envoi(request, monkeypatch):
    monkeypatch.setattr(
        "app.utils.llm.config_llm", lambda *_a, **_k: SimpleNamespace(pret=True, prompt="P")
    )
    return request.param


def _suite(session, ticket, expediteur, *, auteur=None, par=None, texte=_CORPS, **champs):
    session.add(
        TicketEvolution(
            ticket_id=ticket.id,
            type="commentaire",
            contenu=contenu_de_la_suite(expediteur, "", _ENVOI, texte, par),
            auteur_id=auteur.id if auteur else None,
            cree_le=_ENVOI,
            **champs,
        )
    )
    session.commit()


def test_aucun_nom_dans_l_en_tete_et_le_corps_tel_quel(scene, envoi):
    session, ticket, _syndic, cs = scene
    camille = compte(session, prefixe="camille", prenom="Camille", nom="Roussel")
    ticket.description = contenu_de_la_suite(
        "Alix Mercier <a@exemple.test>", "", _ENVOI, _CORPS, "C S"
    )
    session.add(ticket)
    _suite(session, ticket, "Roussel Camille <c@exemple.test>", auteur=cs, par="C S")
    _suite(session, ticket, "Camille R <c@exemple.test>", auteur=camille)
    _suite(session, ticket, "G S <g@syndic.test>", auteur=cs, par="C S")
    _suite(session, ticket, "Luc Perrin <l@syndic.test>", auteur_qualite=QUALITE_SYNDIC)
    avant = [e.contenu for e in _evolutions(session, ticket)]

    message = envoi(session, ticket)

    for nom in ("Mercier", "Roussel", "Camille", "C S", "G S", "Perrin", "de l'écran"):
        assert nom not in message, nom
    quand = "le 12 septembre 2026 à 10:20"
    par_cs = ", transféré par le conseil syndical"
    assert f"Mail reçu d'un correspondant extérieur {quand}{par_cs}" in message
    assert f"Suite (le conseil syndical) : Mail reçu d'un résident {quand}{par_cs}" in message
    assert f"Suite (un résident) : Mail reçu d'un résident {quand} La girafe" in message
    assert f"Mail reçu du syndic {quand}{par_cs}" in message
    assert f"Suite (le syndic) : Mail reçu du syndic {quand} La girafe" in message
    assert message.count(_CORPS) == 5, "ce que la personne a écrit part tel quel"
    #  En base, donc à l'écran, rien n'a changé.
    assert [e.contenu for e in _evolutions(session, ticket)] == avant
    assert "Alix Mercier" in ticket.description


def test_un_compte_supprime_se_dit_ancien_resident(scene, envoi):
    from app.utils.suppression_compte import supprimer_compte

    session, ticket, *_ = scene
    camille = compte(session, prefixe="camille", prenom="Camille", nom="Roussel")
    _suite(session, ticket, "Camille Roussel <c@exemple.test>", auteur=camille)
    supprimer_compte(session, camille.id)
    session.commit()
    session.expire_all()
    assert "Suite (un ancien résident) : Mail reçu d'un ancien résident le" in envoi(
        session, ticket
    )


def test_les_pieces_d_un_transfert_ne_pretent_pas_le_message_a_qui_a_transfere(scene, envoi):
    from app.utils.courriel_pieces_jointes import PIECES_SEULES

    session, ticket, _syndic, cs = scene
    _suite(session, ticket, "Alix Mercier <a@exemple.test>", auteur=cs, texte=PIECES_SEULES)
    assert "Mail reçu d'un correspondant extérieur le" in envoi(session, ticket)
