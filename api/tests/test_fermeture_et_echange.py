"""Fermer les sessions d'un compte et échanger un jeton : deux gestes qui s'attendent.

L'échange et la fermeture prennent tous deux la ligne du compte avant de lire ses jetons
(`auth/jetons_rafraichissement`) : dans un sens comme dans l'autre, aucun jeton neuf ne reste
ouvert. Et un compte désactivé puis rouvert ne retrouve rien de ce qu'il avait ouvert.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.jetons_rafraichissement import revoquer_sessions
from app.models.core import RefreshToken, RoleUtilisateur, Utilisateur
from app.models.ecrans import Television
from app.models.jetons import JetonMontre
from app.routers import auth
from tests.aides_appareils import jeton_de_tv
from tests.aides_concurrence import attend, au_moment_de_valider
from tests.aides_http import client_http, session_ouverte
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_rafraichissement import sessions_ouvertes
from tests.conftest import requete_de_test


def _connecte(moteur) -> tuple[TestClient, int]:
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    return session_ouverte(moteur, http, ident), ident


def _echanger(session: Session, jeton: str) -> None:
    auth.refresh(
        requete_de_test("/auth/refresh"), response=Response(), refresh_token=jeton, session=session
    )


def _ouvertes(moteur, ident: int) -> set[str]:
    with Session(moteur) as s:
        return sessions_ouvertes(s, ident)


def test_un_echange_attend_la_fermeture_en_cours_puis_se_refuse(moteur):
    http, ident = _connecte(moteur)
    jeton = http.cookies["refresh_token"]

    def echange():
        with Session(moteur) as s:
            _echanger(s, jeton)

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        revoquer_sessions(s, ident)
        s.flush()
        attente = fil.submit(echange)
        attend(attente)
        s.commit()
        with pytest.raises(HTTPException) as refus:
            attente.result(timeout=10)
    assert refus.value.status_code == 401
    assert _ouvertes(moteur, ident) == set()


def test_la_fermeture_attend_un_echange_en_cours_et_l_emporte(moteur, monkeypatch):
    http, ident = _connecte(moteur)
    jeton = http.cookies["refresh_token"]

    def ferme():
        with Session(moteur) as s:
            revoquer_sessions(s, ident)
            s.commit()

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        au_moment_de_valider(monkeypatch, s, fil, ferme)
        _echanger(s, jeton)
    assert _ouvertes(moteur, ident) == set()


def test_deux_echanges_du_meme_jeton_gardent_la_meme_session(moteur, monkeypatch):
    """Deux onglets s'éveillent ensemble : aucun n'est renvoyé à la connexion, et la déconnexion
    de l'un ferme bien l'autre."""
    http, ident = _connecte(moteur)
    jeton = http.cookies["refresh_token"]

    def second():
        with Session(moteur) as s:
            _echanger(s, jeton)

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        au_moment_de_valider(monkeypatch, s, fil, second)
        _echanger(s, jeton)
    with Session(moteur) as s:
        jetons = s.exec(select(RefreshToken).where(RefreshToken.user_id == ident)).all()
        assert len([j for j in jetons if not j.revoked]) == 2
        assert len({j.session_id for j in jetons}) == 1


def test_un_compte_rouvert_ne_retrouve_rien_de_ce_qu_il_avait_ouvert(moteur):
    http, ident = _connecte(moteur)
    assert http.post("/montres", json={"plateforme": "watchos"}).status_code == 201
    tv = TestClient(http.app, headers={"Authorization": f"Bearer {jeton_de_tv(moteur, http)}"})
    assert tv.get("/notifications").status_code == 200

    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    for actif in (False, True):
        r = admin.patch(f"/admin/utilisateurs/{ident}", json={"actif": actif})
        assert r.status_code == 200, r.text

    assert tv.get("/notifications").status_code == 401
    assert http.post("/auth/refresh").status_code == 401
    assert _ouvertes(moteur, ident) == set()
    with Session(moteur) as s:
        assert s.get(Utilisateur, ident).actif
        for appareils in (JetonMontre, Television):
            assert not s.exec(select(appareils).where(appareils.utilisateur_id == ident)).all()
