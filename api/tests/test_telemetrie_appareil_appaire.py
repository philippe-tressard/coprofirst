"""La TV d'un compte et la montre comptent leurs pages vues, rattachées au compte (#3195).

« Pour la télémétrie, es-tu capable de distinguer plus finement APP Apple ? » — le
serveur distinguait déjà Apple TV et Apple Watch (#2774), mais ni la TV ni la montre
ne pouvaient poster : `POST /telemetry/collect` ne lisait que le cookie, et un envoi
anonyme aurait ignoré le refus de la mesure posé au profil. Ce que ces tests figent :

- le jeton de la TV ou de la montre RATTACHE le lot à son compte, avec la classe
  d'appareil déclarée ;
- le refus de la mesure, posé au profil, vaut pour l'appareil comme pour le téléphone ;
- l'écran de hall, coupé (#3183), n'a plus de portée : son ancien jeton est refusé (401)
  — jamais compté ;
- un jeton inconnu est refusé (401), sans rien écrire ;
- sans jeton ni cookie, le visiteur anonyme reste enregistré, comme avant.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import app
from app.models.core import RoleUtilisateur, TelemetryEvent
from app.utils.limiter import limiter
from tests.aides_appareils import jeton_d_ecran_d_avant, jeton_de_tv
from tests.aides_http import base_http, client_http

ROUTE = "/telemetry/collect"


@pytest.fixture()
def moteur(batiments):
    with base_http() as m:
        yield m


def _evenements(moteur) -> list[tuple]:
    with Session(moteur) as s:
        return sorted(
            (e.page, e.canal, e.appareil or "", e.user_id)
            for e in s.exec(select(TelemetryEvent)).all()
        )


def _appareil(brut: str) -> TestClient:
    """Le client de l'appareil : son jeton seul, aucun cookie."""
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _jeton_de_montre(telephone: TestClient) -> str:
    r = telephone.post("/montres", json={"plateforme": "watchos"})
    assert r.status_code == 201, r.text
    return r.json()["jeton"]


def _lot(appareil: str, page: str) -> dict:
    return {"canal": "ios", "appareil": appareil, "events": [{"page": page}]}


def test_la_tv_et_la_montre_rattachent_leurs_vues_a_leur_compte(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.propriétaire)
    tv = _appareil(jeton_de_tv(moteur, personne=personne))
    montre = _appareil(_jeton_de_montre(personne))
    limiter.reset()
    assert tv.post(ROUTE, json=_lot("apple_tv", "/flux")).status_code == 204
    assert montre.post(ROUTE, json=_lot("apple_watch", "/notifications")).status_code == 204
    assert _evenements(moteur) == [
        ("/flux", "ios", "apple_tv", ident),
        ("/notifications", "ios", "apple_watch", ident),
    ]


def test_le_refus_du_profil_vaut_pour_l_appareil(moteur):
    personne, _ = client_http(moteur, RoleUtilisateur.résident, opt_out_telemetrie=True)
    tv = _appareil(jeton_de_tv(moteur, personne=personne))
    limiter.reset()
    assert tv.post(ROUTE, json=_lot("apple_tv", "/flux")).status_code == 204
    assert _evenements(moteur) == []


def test_l_ecran_de_hall_n_est_jamais_compte(moteur):
    ecran = _appareil(jeton_d_ecran_d_avant(moteur))
    limiter.reset()
    assert ecran.post(ROUTE, json=_lot("apple_tv", "/ecrans/moi/affiches")).status_code == 401
    assert _evenements(moteur) == []


def test_un_jeton_inconnu_est_refuse_sans_rien_ecrire(moteur):
    limiter.reset()
    reponse = _appareil("pas-un-jeton").post(ROUTE, json=_lot("apple_tv", "/flux"))
    assert reponse.status_code == 401
    assert _evenements(moteur) == []


def test_sans_jeton_ni_cookie_le_visiteur_reste_anonyme(moteur):
    limiter.reset()
    assert TestClient(app).post(ROUTE, json=_lot("iphone", "/a")).status_code == 204
    assert _evenements(moteur) == [("/a", "ios", "iphone", None)]
