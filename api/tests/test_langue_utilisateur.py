"""La langue de l'interface suit chaque utilisateur (#3296, décision du 09/12/2026, #3291).

`Utilisateur.langue` vaut `fr`, `en`, ou `NULL` : « suivre l'appareil ». Le choix
s'écrit au Profil (`PATCH /auth/me`, `""` le rend à l'appareil) et se relit dans
`UserRead.langue`. La langue QUI S'APPLIQUE dépend de la requête — le choix, sinon
l'en-tête `Accept-Language`, sinon le français — : elle se calcule par
`utils/langue.langue_effective` et se sert par `GET /langue`, visiteur compris.

Aucune régression : rien, dans ce lot, ne s'affiche selon cette langue ; un compte
qui n'a rien choisi garde l'application d'aujourd'hui, en français.
"""

from __future__ import annotations

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.routers.auth_profil import MeUpdate, update_me
from app.utils import langue
from tests import aides_base
from tests.aides_http import base_http, client_http
from tests.conftest import requete_de_test


def _modifier(session: Session, user, **champs):
    return update_me(
        requete_de_test("/auth/me", "PATCH"),
        MeUpdate(**champs),
        BackgroundTasks(),
        session=session,
        user=user,
    )


# ── Le choix, au profil ────────────────────────────────────────────────────────


def test_un_compte_neuf_suit_son_appareil(session: Session):
    user = aides_base.compte(session, prefixe="langue")
    assert user.langue is None
    assert _modifier(session, user, prenom="Alix").langue is None


@pytest.mark.parametrize("choix", ["fr", "en"])
def test_le_choix_s_enregistre_et_se_relit(session: Session, choix):
    user = aides_base.compte(session, prefixe="langue")
    lu = _modifier(session, user, langue=choix)
    session.refresh(user)
    assert user.langue == choix and lu.langue == choix


def test_le_vide_rend_le_choix_a_l_appareil(session: Session):
    user = aides_base.compte(session, prefixe="langue", langue="en")
    lu = _modifier(session, user, langue="")
    session.refresh(user)
    assert user.langue is None and lu.langue is None


def test_un_autre_reglage_ne_touche_pas_a_la_langue(session: Session):
    user = aides_base.compte(session, prefixe="langue", langue="en")
    _modifier(session, user, decor_fetes=False)
    session.refresh(user)
    assert user.langue == "en"


@pytest.mark.parametrize("choix", ["de", "EN", "fr-FR", "anglais", " en"])
def test_une_autre_langue_est_refusee_et_rien_ne_s_ecrit(session: Session, choix):
    user = aides_base.compte(session, prefixe="langue")
    with pytest.raises(HTTPException) as refus:
        _modifier(session, user, langue=choix, prenom="Alix")
    assert refus.value.status_code == 400
    session.refresh(user)
    assert user.langue is None and user.prenom == "Prénom"


# ── L'en-tête de l'appareil ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "entete, attendu",
    [
        (None, "fr"),
        ("", "fr"),
        ("en", "en"),
        ("en-GB", "en"),
        ("EN-us", "en"),
        ("fr-CA", "fr"),
        ("de-DE, en;q=0.8, fr;q=0.5", "en"),
        ("fr;q=0.4, en;q=0.9", "en"),
        ("en;q=0, fr;q=0.1", "fr"),
        ("en;q=0", "fr"),
        ("*", "fr"),
        ("de, it", "fr"),
        ("en;q=abc", "fr"),
        ("en;q=nan", "fr"),
        ("en;q=2", "fr"),
        ("en, fr", "en"),
        ("fr, en", "fr"),
        (";;;,,,", "fr"),
        ("en" + ",x" * 2000, "fr"),
    ],
)
def test_la_langue_de_l_appareil(entete, attendu):
    assert langue.langue_de_l_appareil(entete) == attendu


def test_le_choix_prime_sur_l_appareil(session: Session):
    user = aides_base.compte(session, prefixe="langue", langue="fr")
    assert langue.langue_effective(user, "en-GB") == "fr"
    user.langue = None
    assert langue.langue_effective(user, "en-GB") == "en"
    assert langue.langue_effective(None, None) == langue.LANGUE_PAR_DEFAUT == "fr"


# ── La route servie ────────────────────────────────────────────────────────────


def test_un_visiteur_recoit_la_langue_de_son_navigateur():
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        r = http.get("/langue", headers={"Accept-Language": "en-GB,en;q=0.9"})
        assert r.status_code == 200
        assert r.json() == {
            "langue": "en",
            "choix": None,
            "langues": ["fr", "en"],
            "par_defaut": "fr",
        }
        assert "accept-language" in r.headers["vary"].lower()
        assert http.get("/langue").json()["langue"] == "fr"


def test_un_compte_recoit_son_choix_avant_son_navigateur():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident, langue="fr")
        r = http.get("/langue", headers={"Accept-Language": "en"})
        assert r.json()["langue"] == "fr" and r.json()["choix"] == "fr"


def test_un_compte_sans_choix_suit_son_navigateur():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident)
        r = http.get("/langue", headers={"Accept-Language": "en-US"})
        assert r.json()["langue"] == "en" and r.json()["choix"] is None


def test_le_profil_ecrit_la_langue_par_http():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident)
        assert http.get("/auth/me").json()["langue"] is None
        assert http.patch("/auth/me", json={"langue": "en"}).json()["langue"] == "en"
        assert http.get("/langue").json()["langue"] == "en"
        assert http.patch("/auth/me", json={"langue": ""}).json()["langue"] is None
        assert http.patch("/auth/me", json={"langue": "de"}).status_code == 400
