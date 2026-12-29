"""Les mots de passe ratés sur une adresse se comptent par réseau — jamais contre le compte.

La borne est éprouvée depuis UN réseau, par autant d'adresses qu'il en a ; et le titulaire
entre toujours, quoi qu'un inconnu ait essayé ailleurs.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.empreinte_jeton import empreinte
from app.auth.essais_connexion import TROP_D_ESSAIS
from app.auth.jwt import hash_password
from app.main import app
from app.models.core import PasswordResetToken, Utilisateur
from app.utils import horloge
from app.utils import limiter as limites
from app.utils.reseau import reseau
from tests.aides_base import compte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

MOT_DE_PASSE = "Essai-Borne-1"
ESSAIS = 4
ROUTES = {"/auth/login": "password", "/auth/passkeys/secours": "mot_de_passe"}


@pytest.fixture(autouse=True)
def bornes_courtes(monkeypatch):
    """Peu d'essais, pour un test bref ; la limite à la minute, seule, ne doit pas répondre."""
    from app.auth import essais_connexion

    monkeypatch.setattr(essais_connexion, "LIMITE_ESSAIS_PAR_ADRESSE", f"{ESSAIS}/hour")
    assert ESSAIS < int(limites.LIMITE_SECRET_EPROUVE.split("/")[0])


@pytest.fixture()
def adresse(moteur) -> str:
    with Session(moteur) as s:
        return compte(
            s, prefixe="visee", hashed_password=hash_password(MOT_DE_PASSE), email_verifie=True
        ).email


def _essayer(depuis: str, adresse: str, secret: str = "Pas-Le-Bon-1", route="/auth/login"):
    http = TestClient(app, client=(depuis, 40000))
    return http.post(route, json={"email": adresse, ROUTES[route]: secret})


def _epuiser(depuis: str, adresse: str) -> None:
    for _ in range(ESSAIS):
        assert _essayer(depuis, adresse).status_code == 401


@pytest.mark.parametrize("route", ROUTES)
def test_passe_la_borne_le_mot_de_passe_ne_s_eprouve_plus(adresse, route):
    _epuiser("192.0.2.10", adresse)
    refus = _essayer("192.0.2.10", adresse.upper(), MOT_DE_PASSE, route)
    assert (refus.status_code, refus.json()["detail"]) == (429, TROP_D_ESSAIS)


def test_le_titulaire_entre_depuis_son_reseau(adresse):
    _epuiser("192.0.2.11", adresse)
    assert _essayer("198.51.100.7", adresse, MOT_DE_PASSE).status_code == 200


def test_une_adresse_sans_compte_recoit_le_meme_refus(moteur):
    inconnue = "personne@exemple.test"
    _epuiser("192.0.2.12", inconnue)
    refus = _essayer("192.0.2.12", inconnue)
    assert (refus.status_code, refus.json()["detail"]) == (429, TROP_D_ESSAIS)


def test_un_mot_de_passe_pose_par_le_lien_sert_aussitot(adresse, moteur):
    """Le refus conseille « Mot de passe oublié » : ce chemin doit aboutir, du même réseau."""
    _epuiser("192.0.2.14", adresse)
    with Session(moteur) as s:
        ident = s.exec(select(Utilisateur.id).where(Utilisateur.email == adresse)).one()
        s.add(
            PasswordResetToken(
                user_id=ident,
                token=empreinte("jeton-essai"),
                expires_at=horloge.maintenant() + timedelta(hours=1),
            )
        )
        s.commit()
    neuf = "Autre-Borne-2"
    http = TestClient(app, client=("192.0.2.14", 40000))
    corps = {"token": "jeton-essai", "nouveau_mot_de_passe": neuf}
    assert http.post("/auth/reinitialiser-mot-de-passe", json=corps).status_code == 204
    assert _essayer("192.0.2.14", adresse, neuf).status_code == 200


def test_une_autre_adresse_et_une_reussite_ne_comptent_pas(adresse, moteur):
    for _ in range(ESSAIS - 1):
        assert _essayer("192.0.2.13", adresse).status_code == 401
    assert _essayer("192.0.2.13", adresse, MOT_DE_PASSE).status_code == 200
    assert _essayer("192.0.2.13", "autre@exemple.test").status_code == 401


def test_les_adresses_ipv6_d_un_meme_reseau_ne_font_qu_un_visiteur(adresse):
    for i in range(ESSAIS):
        assert _essayer(f"2001:db8:1:2::{i + 1}", adresse).status_code == 401
    assert _essayer("2001:db8:1:2:ffff::9", adresse, MOT_DE_PASSE).status_code == 429
    assert _essayer("2001:db8:1:3::1", adresse, MOT_DE_PASSE).status_code == 200


def test_la_limite_d_une_route_vaut_aussi_pour_le_reseau_ipv6(moteur):
    plafond = int(limites.LIMITE_SECRET_EPROUVE.split("/")[0])
    codes = [
        _essayer(f"2001:db8:5:5::{i + 1}", f"p{i}@exemple.test").status_code
        for i in range(plafond + 1)
    ]
    assert codes == [401] * plafond + [429]


@pytest.mark.parametrize(
    ("recue", "attendu"),
    [
        ("192.0.2.1", "192.0.2.1"),
        ("::ffff:192.0.2.1", "192.0.2.1"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("testclient", "testclient"),
        ("", ""),
    ],
)
def test_le_reseau_d_une_adresse(recue, attendu):
    assert reseau(recue) == attendu
