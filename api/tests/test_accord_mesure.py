"""La mesure d'audience ne porte un compte que s'il l'a accepté (#4226).

Trois états, trois effets : Oui — la vue porte le compte ; Non — rien ne s'enregistre et
l'historique s'efface ; pas encore répondu — la vue est comptée sans identifiant.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi import Response
from sqlmodel import Session, select

from app.auth.origine_session import SITE
from app.auth.session_ouverte import ouvrir_session
from app.models.core import Utilisateur
from app.models.roles import RoleUtilisateur
from app.models.telemetrie import DerniereVisite, PresenceMensuelle, TelemetryEvent
from app.utils import horloge, telemetrie_compte
from app.utils.telemetrie_lecture import top_utilisateurs
from tests.aides_base import compte
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)

#: UTC naïf : le 28 à 23 h 30 UTC est déjà le 29 à Paris, l'hiver.
LUNDI_MATIN, LUNDI_SOIR = datetime(2026, 12, 28, 8), datetime(2026, 12, 28, 22)
MARDI_A_PARIS = datetime(2026, 12, 28, 23, 30)
SANS_REPONSE = {"opt_out_telemetrie": True, "telemetrie_repondu_le": None}
VUE = {"events": [{"page": "/tableau-de-bord"}]}


def _vues(moteur) -> list[int | None]:
    with Session(moteur) as s:
        return [e.user_id for e in s.exec(select(TelemetryEvent)).all()]


def _repondre(http, *, accepte: bool) -> None:
    r = http.patch("/auth/me/opt-out-telemetrie", json={"opt_out_telemetrie": not accepte})
    assert r.status_code == 204, r.text


def test_un_compte_neuf_n_a_rien_accepte():
    neuf = Utilisateur(email="neuf@exemple.test", nom="N", prenom="P", hashed_password="x")
    assert neuf.opt_out_telemetrie is True and neuf.telemetrie_repondu_le is None


def test_sans_reponse_la_vue_est_comptee_sans_le_compte(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    assert http.get("/auth/me").json()["telemetrie_a_demander"] is True
    assert http.post("/telemetry/collect", json=VUE).status_code == 204
    assert _vues(moteur) == [None]


@pytest.mark.parametrize(
    "envoi",
    [
        {"canal": "ios", "appareil": "iphone", **VUE},
        {"canal": "android", "appareil": "telephone", **VUE},
        {"canal": "android", **VUE},  # une version qui ne dit pas l'appareil
    ],
    ids=["iphone", "android", "android sans appareil"],
)
def test_une_app_qui_ignore_la_question_est_comptee_sans_le_compte(moteur, envoi):
    """Les apps installées avant la question envoient encore : accepté, sans identifiant."""
    http, _ = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    assert http.post("/telemetry/collect", json=envoi).status_code == 204
    assert _vues(moteur) == [None]


def test_un_oui_sans_date_ne_vaut_pas_accord():
    """Un compte créé par l'image d'avant porte `False` sans avoir répondu."""
    muet = Utilisateur(id=5, opt_out_telemetrie=False, telemetrie_repondu_le=None)
    assert telemetrie_compte.compte_a_rattacher(muet) is None


def test_un_oui_rattache_les_vues_suivantes_et_date_l_accord(moteur):
    http, moi = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    _repondre(http, accepte=True)
    http.post("/telemetry/collect", json=VUE)
    assert _vues(moteur) == [moi]
    lu = http.get("/auth/me").json()
    assert lu["telemetrie_a_demander"] is False and lu["opt_out_telemetrie"] is False
    export = http.get("/auth/me/telemetrie").json()
    assert export["accord"] is True and export["repondu_le"]


def test_un_non_efface_l_historique_et_arrete_tout(moteur):
    http, moi = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    with Session(moteur) as s:
        s.add(TelemetryEvent(user_id=moi, page="/"))
        s.add(PresenceMensuelle(mois="2026-11", user_id=moi))
        s.add(DerniereVisite(user_id=moi, jour="2026-11-30"))
        s.commit()
    _repondre(http, accepte=False)
    http.post("/telemetry/collect", json=VUE)
    assert _vues(moteur) == []
    with Session(moteur) as s:
        assert s.exec(select(PresenceMensuelle)).all() == []
        assert s.get(DerniereVisite, moi) is None
    lu = http.get("/auth/me").json()
    assert lu["telemetrie_a_demander"] is False and lu["opt_out_telemetrie"] is True


def test_le_palmares_ne_nomme_que_les_comptes_qui_ont_accepte(moteur):
    with Session(moteur) as s:
        oui, muet = compte(s).id, compte(s, **SANS_REPONSE).id
        for ident in (oui, muet):
            s.add(TelemetryEvent(user_id=ident, page="/"))
        s.commit()
        depuis = datetime(2026, 1, 1)  # la fenêtre n'est pas ce qu'on éprouve : loin derrière
        assert [ligne[0] for ligne in top_utilisateurs(s, depuis)] == [oui]


@pytest.mark.parametrize(("demo", "attendu"), [(False, True), (True, False)])
def test_la_demo_ne_pose_pas_la_question(monkeypatch, demo, attendu):
    monkeypatch.setattr(telemetrie_compte, "est_demo", lambda: demo)
    assert telemetrie_compte.accord_a_demander(Utilisateur(**SANS_REPONSE)) is attendu


def test_les_reponses_se_lisent_par_nom_et_l_administration_seule(moteur):
    """#4257 : oui, non, sans réponse — un compte fermé n'est dans aucun des trois."""
    refus = {"opt_out_telemetrie": True, "telemetrie_repondu_le": horloge.maintenant()}
    accord = {"opt_out_telemetrie": False, "telemetrie_repondu_le": horloge.maintenant()}
    with Session(moteur) as s:
        oui = compte(s, **accord)
        non = compte(s, **refus)
        compte(s, **SANS_REPONSE)
        compte(s, actif=False, **accord)
        ids = (oui.id, non.id)
    admin, _ = client_http(moteur, RoleUtilisateur.admin, **SANS_REPONSE)
    d = admin.get("/mesure-audience/reponses").json()
    assert [p["user_id"] for p in d["acceptent"]] == [ids[0]]
    assert [p["user_id"] for p in d["refusent"]] == [ids[1]]
    assert d["sans_reponse"] == 2  # le compte sans réponse et l'administrateur
    resident, _ = client_http(moteur, RoleUtilisateur.résident, **accord)
    assert resident.get("/mesure-audience/reponses").status_code == 403


def _venir(moteur, ident: int, quand: datetime) -> None:
    """Une connexion, ou le renouvellement de session d'un compte resté connecté."""
    with Session(moteur) as s:
        ouvrir_session(s, s.get(Utilisateur, ident), Response(), quand, origine=SITE)


def _question(http) -> bool:
    return http.get("/auth/me").json()["telemetrie_question_a_poser"]


def test_la_question_attend_une_visite_d_un_autre_jour(moteur):
    """Le jour civil est celui de Paris, pas celui du serveur."""
    http, moi = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    for quand, attendue in [(LUNDI_MATIN, False), (LUNDI_SOIR, False), (MARDI_A_PARIS, True)]:
        _venir(moteur, moi, quand)
        assert _question(http) is attendue, quand
    #  Ni répondue ni fermée : elle reste, même le même jour.
    _venir(moteur, moi, MARDI_A_PARIS)
    assert _question(http) is True


def test_fermee_la_question_ne_revient_plus_et_rien_n_est_accepte(moteur):
    http, moi = client_http(
        moteur, RoleUtilisateur.résident, telemetrie_question="a_poser", **SANS_REPONSE
    )
    assert _question(http) is True
    assert http.post("/auth/question-mesure/fermer").status_code == 204
    for quand in (LUNDI_MATIN, MARDI_A_PARIS):
        _venir(moteur, moi, quand)
        assert _question(http) is False
    #  Fermer n'est pas répondre : toujours comptée sans le compte, et le choix reste ouvert.
    assert http.get("/auth/me").json()["telemetrie_a_demander"] is True
    http.post("/telemetry/collect", json=VUE)
    assert _vues(moteur) == [None]
    _repondre(http, accepte=True)
    http.post("/telemetry/collect", json=VUE)
    assert _vues(moteur) == [None, moi]


def test_qui_a_repondu_au_profil_n_est_pas_interroge(moteur):
    http, moi = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    _repondre(http, accepte=False)
    for quand in (LUNDI_MATIN, MARDI_A_PARIS):
        _venir(moteur, moi, quand)
    assert _question(http) is False
