"""Les coroutines de l'assistant ne lisent pas la base sur la boucle (#3500).

#3481 a sorti du fil de la boucle tout `session.…` écrit dans une coroutine. Restaient
celles qui PASSENT la session à une fonction synchrone qui lit la base — `config_llm`,
`ou_404`, une lecture de domaine — avant ou après avoir attendu le modèle. Le relevé
du code les compte (`test_coroutines_attendent.py`) ; ce fichier mesure le FAIT :
jouée sur une vraie boucle, chacune n'émet aucune instruction SQL dans son fil
(`aides_boucle.sql_sur_la_boucle`).

Seul le réseau est simulé (`llm._appeler`, le client httpx, le serveur SMTP) : les
réglages, les limites et le journal de `llm.demander` sont les vrais, lus en base.
"""

from __future__ import annotations

import asyncio

from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.affaires_liees import AffaireLiee
from app.utils import llm
from app.utils.llm import ErreurLLM
from tests.aides_base import compte
from tests.aides_boucle import exiger_aucune, sql_sur_la_boucle
from tests.aides_doubles import faux_smtp  # noqa: F401 — fixture importée par son nom
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_httpx import FausseReponse, faux_client
from tests.aides_reglages import remplacer_reglages
from tests.aides_suivi import affaire_ouverte


def _assistant_pret(session, monkeypatch, *usages: str, texte: str = "{}") -> list:
    """Les vrais réglages de ces usages, en base ; le modèle répond `texte`. Rend la
    liste des appels au réseau — un test qui n'y arrive pas ne prouverait rien."""
    reglages = {"llm_actif": "1", "llm_api_key": "sk-x"}
    for usage in usages:
        reglages |= {f"llm_{usage}_actif": "1", f"llm_{usage}_modele": "modele-test"}
    remplacer_reglages(session, **reglages)
    appels: list = []

    async def _appeler(*_args, **_kw):
        appels.append(1)
        return llm.Reponse(texte, 0)

    monkeypatch.setattr(llm, "_appeler", _appeler)
    return appels


def _mesurer(coroutine) -> None:
    """Joue la coroutine ; une réponse que le modèle rend illisible ne compte pas, une
    instruction SQL dans le fil de la boucle, si."""
    with sql_sur_la_boucle() as vues:
        try:
            asyncio.run(coroutine)
        except ErreurLLM:
            pass
    exiger_aucune(vues)


# ── Les utilitaires ─────────────────────────────────────────────────────────


def test_le_test_de_connexion_ne_lit_pas_la_base_sur_la_boucle(session, monkeypatch):
    from app.utils.llm_connexion import tester

    appels = _assistant_pret(session, monkeypatch, "description", texte="opérationnel")
    _mesurer(tester(session, "description", demandeur=None))
    assert appels


def test_la_liste_des_modeles_ne_lit_pas_la_base_sur_la_boucle(session, monkeypatch):
    import httpx

    from app.utils.llm_modeles import modeles_disponibles

    _assistant_pret(session, monkeypatch)
    requetes: list = []
    monkeypatch.setattr(
        httpx, "AsyncClient", faux_client(FausseReponse({"data": [{"id": "m"}]}), requetes)
    )
    _mesurer(modeles_disponibles(session))
    assert requetes, "la liste n'a pas été demandée au fournisseur"


def test_la_reecriture_d_une_description_ne_lit_pas_la_base_sur_la_boucle(session, monkeypatch):
    from app.utils.assistant_description import Demande, retravailler
    from app.utils.llm_usages import USAGE_DESCRIPTION

    appels = _assistant_pret(session, monkeypatch, USAGE_DESCRIPTION)
    auteur = compte(session, prefixe="auteur")
    demande = Demande(
        entite="ticket",
        titre="Porte du hall",
        description="Elle claque.",
        contexte={},
        precision=None,
        avec_titre=True,
    )
    _mesurer(retravailler(session, demande, demandeur=auteur.id))
    assert appels


def test_la_lecture_d_un_courriel_ne_lit_pas_la_base_sur_la_boucle(session, monkeypatch):
    from app.utils.ia_courriel import lire_un_courriel
    from app.utils.reponse_courriel import USAGE_REPONSE_COURRIEL

    appels = _assistant_pret(session, monkeypatch, USAGE_REPONSE_COURRIEL)
    _mesurer(lire_un_courriel(session, usage=USAGE_REPONSE_COURRIEL, texte="Bonjour."))
    assert appels


# ── Les routes ──────────────────────────────────────────────────────────────


def test_l_essai_smtp_ne_lit_pas_la_base_sur_la_boucle(moteur, faux_smtp):
    with Session(moteur) as s:
        remplacer_reglages(
            s, smtp_enabled="1", smtp_host="smtp.exemple.test", smtp_from="noreply@exemple.test"
        )
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    with sql_sur_la_boucle() as vues:
        reponse = admin.post("/config/smtp-test", json={"email": "essai@example.com"})
    assert reponse.status_code == 200, reponse.text
    exiger_aucune(vues)


def test_la_synthese_d_un_contrat_ne_lit_pas_la_base_sur_la_boucle(moteur, monkeypatch):
    from tests.aides_synthese_contrat import _config, _contrat, _document

    with Session(moteur) as s:
        _config(s, llm_envoi_document="0")
        contrat = _contrat(s)
        _document(s, contrat)
        contrat_id = contrat.id
    appels: list = []

    async def _appeler(*_args, **_kw):
        appels.append(1)
        return llm.Reponse("Synthèse.", 0)

    monkeypatch.setattr(llm, "_appeler", _appeler)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with sql_sur_la_boucle() as vues:
        reponse = cs.post(f"/prestataires/contrats/{contrat_id}/synthese")
    assert reponse.status_code == 200, reponse.text
    assert appels
    exiger_aucune(vues)


def test_le_resume_des_affaires_ne_lit_pas_la_base_sur_la_boucle(moteur, monkeypatch):
    from app.utils.suivi_affaires.resumes import USAGE_SYNTHESE_AFFAIRES_EN_COURS

    affaire_ouverte(moteur, "Interphone muet", jours=12)
    with Session(moteur) as s:
        appels = _assistant_pret(s, monkeypatch, USAGE_SYNTHESE_AFFAIRES_EN_COURS)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with sql_sur_la_boucle() as vues:
        reponse = cs.post("/suivi-affaires/resumes")
    assert reponse.status_code in (200, 400), reponse.text  # 400 : réponse illisible
    assert appels
    exiger_aucune(vues)


def test_la_proposition_de_fusion_ne_lit_pas_la_base_sur_la_boucle(moteur, monkeypatch):
    from app.utils.fusion_en_cours_ia import USAGE_FUSION_AFFAIRES

    a = affaire_ouverte(moteur, "Fuite toiture", jours=30)
    b = affaire_ouverte(moteur, "Tache plafond", jours=20)
    with Session(moteur) as s:
        s.add(AffaireLiee(affaire_id=min(a, b), liee_id=max(a, b)))
        s.commit()
        appels = _assistant_pret(s, monkeypatch, USAGE_FUSION_AFFAIRES)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with sql_sur_la_boucle() as vues:
        reponse = cs.post("/suivi-affaires/fusions/proposition", json={"ids": [a, b]})
    assert reponse.status_code in (200, 400), reponse.text  # 400 : réponse illisible
    assert appels
    exiger_aucune(vues)
