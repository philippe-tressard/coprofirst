"""Les coroutines qui attendent ne lisent ni n'écrivent la base sur la boucle (#3481).

`test_coroutines_attendent.py` compte, dans le code, les `session.…` d'une coroutine ;
il ne voit ni `ou_404(session, …)`, ni une règle qui lit la base, ni un attribut expiré
après un commit, relu en silence. Ce fichier mesure le FAIT : une coroutine jouée sur une
vraie boucle n'émet aucune instruction SQL dans le fil de la boucle
(`aides_boucle.sql_sur_la_boucle`).
"""

from __future__ import annotations

import asyncio

import pytest

from sqlmodel import select

from app.models.core import ConfigSite, ModeleEmail
from app.seed import EMAIL_TEMPLATES
from tests.aides_doubles import faux_smtp  # noqa: F401 — fixture importée par son nom
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_base import compte
from tests.aides_boucle import sql_sur_la_boucle

pytestmark = pytest.mark.avec_base


def _courriel_pret(session, code: str = "compte_active") -> None:
    _code, libelle, sujet, corps, _ = next(t for t in EMAIL_TEMPLATES if t[0] == code)
    session.add(ModeleEmail(code=code, libelle=libelle, sujet=sujet, corps_html=corps, actif=True))
    session.add(ConfigSite(cle="smtp_enabled", valeur="1"))
    session.commit()


def _sans_sql_sur_la_boucle(session, coroutine) -> object:
    with sql_sur_la_boucle(session.get_bind()) as vues:
        rendu = asyncio.run(coroutine)
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)
    return rendu


def test_un_courriel_ne_lit_pas_la_base_sur_la_boucle(session, faux_smtp):
    from app.utils.email import send_email

    _courriel_pret(session)
    destinataire = compte(session, prefixe="dest", email="dest@example.com")
    parti = _sans_sql_sur_la_boucle(
        session,
        send_email(
            "compte_active",
            destinataire.email,
            {"destinataire": {"prenom": "Prénom", "nom": "Nom"}},
            session,
            destinataire_id=destinataire.id,
        ),
    )
    assert parti is True and len(faux_smtp) == 1, "la mesure n'a rien envoyé"


def test_un_courriel_groupe_ne_lit_pas_la_base_sur_la_boucle(session, faux_smtp):
    from app.utils.email import send_email_group

    _courriel_pret(session)
    a = compte(session, prefixe="a", email="a@example.com")
    b = compte(session, prefixe="b", email="b@example.com")
    _sans_sql_sur_la_boucle(
        session,
        send_email_group(
            "compte_active",
            [(a.id, a.email), (b.id, b.email)],
            {"destinataire": {"prenom": "Prénom", "nom": "Nom"}},
            session,
        ),
    )
    assert len(faux_smtp) == 1, "la mesure n'a rien envoyé"


def test_une_inscription_au_registre_ne_lit_pas_la_base_sur_la_boucle(monkeypatch):
    """Les trois routes du registre ne lisent sur la boucle que le corps reçu."""
    from app.registre import signature
    from tests.aides_registre import demande_inscription, envoyer_inscription, registre_allume

    with registre_allume(monkeypatch):
        privee, cle = signature.generer_paire()
        with sql_sur_la_boucle() as vues:
            reponse = envoyer_inscription(demande_inscription(cle), privee)
    assert reponse.status_code == 201, reponse.text
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)


def test_un_point_du_conseil_ne_lit_pas_la_base_sur_la_boucle(moteur, monkeypatch):
    """Terminer, valider par les liens, expédier le PDF : la base dans le pool de fils."""
    from app.models.core import RoleUtilisateur
    from tests.aides_http import client_http
    from tests.aides_points_conseil import intercepter_envois, liens, point_termine

    envois = intercepter_envois(monkeypatch)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    anonyme, _ = client_http(moteur, None)
    with sql_sur_la_boucle() as vues:
        point_termine(moteur, cs)
        for jeton in liens(envois):
            assert anonyme.post(f"/points-conseil/lien/{jeton}/valider").status_code == 200
    assert "point_conseil_valide" in {e["code"] for e in envois}, "rien n'a été expédié"
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)


def test_une_question_a_l_ia_ne_lit_pas_la_base_sur_la_boucle(session, monkeypatch):
    """Réglages, limites et journal de `llm.demander` : la base dans le pool de fils."""
    from app.utils import llm
    from app.models.ia import AppelIA
    from tests.aides_synthese_contrat import _config

    _config(session)

    async def _appeler(*_args, **_kw):
        return llm.Reponse("Synthèse.", 0)

    monkeypatch.setattr(llm, "_appeler", _appeler)
    rep = _sans_sql_sur_la_boucle(
        session,
        llm.demander(session, usage="synthese_contrat", message="contrat", demandeur=None),
    )
    assert rep.texte == "Synthèse."
    assert session.exec(select(AppelIA)).all(), "l'appel n'a pas été journalisé"


def test_une_synthese_d_affaire_ne_lit_pas_la_base_sur_la_boucle(moteur, monkeypatch):
    """Produire, relancer, puis l'avis au conseil (tâche de fond) : la base dans le pool."""
    import json
    from datetime import timedelta
    from types import SimpleNamespace

    from sqlmodel import Session

    from app.models.core import RoleUtilisateur, Ticket
    from app.utils import horloge, llm
    from tests.aides_http import client_http

    avis: list[str] = []

    async def _envoi_groupe(code, to_recipients, context, session=None, **_):
        avis.append(code)

    async def _demander(session, *, usage, message, consigne=None, **_):
        texte = json.dumps({"synthese": "<p>Récit</p>", "difficultes": "", "amelioration": ""})
        return SimpleNamespace(texte=texte, jetons_entree=10, jetons_sortie=5, jetons_cache=0)

    monkeypatch.setattr("app.utils.email.send_email_group", _envoi_groupe)
    monkeypatch.setattr(llm, "config_llm", lambda *_a, **_k: SimpleNamespace(pret=True, prompt="P"))
    monkeypatch.setattr(llm, "demander", _demander)
    #  L'avis part d'une tâche de fond, qui ouvre sa propre session : celle du test.
    monkeypatch.setattr("app.contexte.nouvelle_session", lambda: Session(moteur))
    cs, cs_id = client_http(moteur, RoleUtilisateur.conseil_syndical)
    maintenant = horloge.maintenant()
    with Session(moteur) as s:
        ticket = Ticket(
            numero="TK-BOUCLE1",
            titre="Ascenseur arrêté",
            description="<p>Bloqué.</p>",
            categorie="panne",
            equipement="ascenseur",
            statut="résolu",
            auteur_id=cs_id,
            cree_le=maintenant - timedelta(days=5),
            ferme_le=maintenant,
        )
        s.add(ticket)
        s.commit()
        ticket_id = ticket.id
    with sql_sur_la_boucle() as vues:
        produite = cs.post(f"/tickets/{ticket_id}/synthese/produire")
        relancee = cs.post(
            f"/tickets/{ticket_id}/synthese/relancer", json={"prompt_complement": "Court"}
        )
    assert produite.status_code == 201, produite.text
    assert relancee.status_code == 200, relancee.text
    assert avis == ["synthese_a_valider"], "l'avis au conseil n'est pas parti"
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)


def test_la_mesure_voit_une_instruction_sur_la_boucle(session):
    """Cas zéro : une lecture faite dans la coroutine elle-même est relevée."""

    async def lit():
        return session.exec(select(ConfigSite)).all()

    with sql_sur_la_boucle(session.get_bind()) as vues:
        asyncio.run(lit())
    assert vues, "l'écouteur ne voit plus rien : la mesure est muette"
