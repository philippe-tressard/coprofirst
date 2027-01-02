"""Un client HTTP authentifié pour de VRAIS, sur une base en mémoire (#1569).

Trois fichiers de tests écrivaient le même montage — surcharger `get_session`,
poser le jeton dans le cookie — chacun à sa façon, et deux d'entre eux
surchargeaient `get_current_user` (ou `require_cs_or_admin`) : ils ne pouvaient
donc plus vérifier ce qui compte, qu'un anonyme est refusé et qu'un résident ne
passe pas une porte réservée au conseil. Ici l'authentification est la VRAIE :
un jeton émis par `creer_jeton_acces`, relu par `get_current_user`. Seule la base
est remplacée.

`base_http` et `client_http` sont des fonctions : un test choisit son rôle à chaque
appel. La fixture `moteur` qui branche la base le temps d'un test, recopiée dans
cinquante-huit fichiers jusqu'au 13/12/2026 (#3440), s'importe d'ici :
`from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur``.
"""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from fastapi import Response
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.jwt import creer_jeton_acces
from app.auth.session_ouverte import ouvrir_session
from app.database import get_session
from app.main import app
from app.models.core import RoleUtilisateur, Utilisateur
from app.utils.limiter import limiter
from tests.aides_base import compte, moteur_de_test


@contextmanager
def base_http(*, cles_etrangeres: bool = False):
    """Une base en mémoire PARTAGÉE, branchée sur l'application le temps du bloc.

    `cles_etrangeres` : la règle de la production, pour qui juge une suppression
    (`moteur_de_test`). Rend le moteur. Les surcharges et les plafonds de débit repartent à zéro à la
    sortie : un test qui laisserait sa base branchée ferait lire la sienne au suivant.
    """
    moteur = moteur_de_test(cles_etrangeres=cles_etrangeres)

    def _session():
        with Session(moteur) as s:
            yield s

    app.dependency_overrides[get_session] = _session
    limiter.reset()
    try:
        yield moteur
    finally:
        app.dependency_overrides.clear()
        limiter.reset()


@pytest.fixture(name="moteur")
def moteur_fixture():
    """La base branchée sur l'application, le temps d'un test (`base_http`)."""
    with base_http() as moteur:
        yield moteur


@pytest.fixture(name="moteur")
def moteur_et_batiments_fixture(batiments):
    """La même, posée après l'arbre des quatre bâtiments (`batiments`, conftest)."""
    with base_http() as moteur:
        yield moteur


def client_du_compte(ident: int) -> TestClient:
    """Un client connecté avec ce compte, déjà en base."""
    http = TestClient(app)
    http.cookies.set("access_token", creer_jeton_acces(ident, "x"))
    return http


def client_http(moteur, role: RoleUtilisateur | None, **champs) -> tuple[TestClient, int | None]:
    """Un client anonyme (`role=None`), ou connecté avec un compte ACTIF de ce rôle.

    Rend aussi l'identifiant du compte (`None` pour l'anonyme). `champs` passe tel
    quel à `aides_base.compte` (`statut=`, `batiment_id=`…).
    """
    if role is None:
        return TestClient(app), None
    with Session(moteur) as s:
        ident = compte(
            s,
            prefixe=role.value,
            **{"nom": role.value, "prenom": "Test", "roles_json": role.value, **champs},
        ).id
    return client_du_compte(ident), ident


def session_ouverte(moteur, http: TestClient, ident: int, origine: str | None = None) -> TestClient:
    """Donne à `http` une VRAIE session de ce compte — les cookies d'`ouvrir_session` —, ouverte
    depuis `origine` (`auth/origine_session`)."""
    with Session(moteur) as s:
        reponse = Response()
        ouvrir_session(s, s.get(Utilisateur, ident), reponse, origine=origine)
    http.cookies.clear()
    for entete in reponse.headers.getlist("set-cookie"):
        nom, valeur = entete.split(";", 1)[0].split("=", 1)
        http.cookies.set(nom, valeur)
    return http


def client_au_jeton(moteur, brut: str):
    """Un client SANS cookie, qui ne présente que ce jeton d'appareil : la montre, ou
    l'extension du téléphone qui lit une alerte (#4053)."""
    http, _ = client_http(moteur, None)
    http.headers["Authorization"] = f"Bearer {brut}"
    return http


def schema_servi(chemin: str, methode: str, code: str = "200") -> str:
    """La référence (`$ref`) du schéma qu'une route déclare au contrat — l'objet, ou
    l'élément d'une liste. Écrite une fois pour les tests des « gestes servis »
    (affiches de hall, délégations), qui la portaient chacun (#2950)."""
    reponse = app.openapi()["paths"][chemin][methode]["responses"][code]
    schema = reponse["content"]["application/json"]["schema"]
    return schema.get("$ref") or schema["items"]["$ref"]


def connecter(email: str, mot_de_passe: str, adresse: str = "https://testserver") -> TestClient:
    """Un client dont la session est ouverte par `POST /auth/login` — la VRAIE connexion,
    cookies compris. Écrite dans deux fichiers de tests avant #3775."""
    http = TestClient(app, base_url=adresse)
    r = http.post("/auth/login", json={"email": email, "password": mot_de_passe})
    assert r.status_code == 200, r.text
    return http
