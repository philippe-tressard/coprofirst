"""Se connecter à une installation suspendue, par toutes les voies (D20, #4046).

## Ce que la suite tient

La suspension laisse entrer, lire et exporter. La connexion par passkey (#3775) est venue
après la liste des gestes ouverts et n'y était pas : un administrateur tenu à sa passkey ne
pouvait plus entrer.

- chaque rôle entre par sa passkey comme il entre par son mot de passe ;
- entré, il LIT : la garde lui refuse les écritures, et l'export reste à l'administrateur ;
- un compte que la connexion refuse hors suspension reste refusé, par la même phrase ;
- des routes des passkeys, seules les deux de la connexion s'ouvrent ;
- toute route qui ouvre une session est dans la liste : une voie neuve ne s'oublie plus.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.jwt import hash_password
from app.inscription import suspension
from app.main import app
from app.models.core import RoleUtilisateur, Utilisateur
from tests.aides_base import compte
from tests.aides_baux import replique_au_bail
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_passkeys import Appareil, enregistrer, entrer, origine
from tests.aides_sources import operations_montees, routes_qui_atteignent

pytestmark = pytest.mark.avec_base

MOT_DE_PASSE = "Suspension-Passkey-1"

#: Les deux routes de la connexion par passkey : le défi, puis la preuve.
CONNEXION_PAR_PASSKEY = {
    ("POST", "/auth/passkeys/connexion/defi"),
    ("POST", "/auth/passkeys/connexion"),
}

#: Ce qui ouvre une session, et ce qui en tire le défi.
ENTREES = {"ouvrir_session", "options_de_connexion"}

#: Des écritures de natures différentes : contenu, profil, passkeys du compte.
ECRITURES = (
    ("POST", "/tickets"),
    ("PATCH", "/auth/me"),
    ("POST", "/auth/passkeys/defi"),
    ("POST", "/auth/passkeys"),
    ("DELETE", "/auth/passkeys/1"),
)


def _visiteur() -> TestClient:
    return TestClient(app, base_url="https://testserver")


def _compte_a_passkey(moteur, role: str, *, exigible: bool = False) -> tuple[str, Appareil]:
    """Un compte de ce rôle et l'appareil qui porte sa passkey, posée AVANT la suspension."""
    with Session(moteur) as s:
        email = compte(
            s,
            prefixe="suspension-passkey",
            hashed_password=hash_password(MOT_DE_PASSE),
            email_verifie=True,
            roles_json=role,
            passkey_exigible=exigible,
        ).email
    appareil = Appareil(origine())
    enregistrer(connecter(email, MOT_DE_PASSE), appareil, MOT_DE_PASSE)
    return email, appareil


def _refusee_par_la_garde(reponse) -> bool:
    return reponse.status_code == 403 and reponse.json().get("detail") == suspension.MESSAGE


@pytest.fixture
def suspendre(monkeypatch, tmp_path):
    return lambda: replique_au_bail(monkeypatch, tmp_path, etat="suspendue")


@pytest.mark.parametrize("role", [r.value for r in RoleUtilisateur])
def test_chaque_role_entre_par_sa_passkey_et_ne_fait_que_lire(moteur, suspendre, role):
    email, appareil = _compte_a_passkey(moteur, role)
    suspendre()

    assert connecter(email, MOT_DE_PASSE).get("/auth/me").status_code == 200, "le témoin"
    http = _visiteur()
    reponse = entrer(http, appareil)
    assert reponse.status_code == 200, reponse.text
    assert http.get("/auth/me").json()["email"] == email

    passees = [
        f"{methode} {chemin}"
        for methode, chemin in ECRITURES
        if not _refusee_par_la_garde(http.request(methode, chemin, json={}))
    ]
    assert passees == [], f"écritures servies au rôle {role} : {passees}"

    export = http.post("/admin/export-copropriete/verifier")
    assert export.status_code == (200 if role == RoleUtilisateur.admin.value else 403)
    assert not _refusee_par_la_garde(export), "l'export se juge au rôle, pas à la suspension"


def test_l_administrateur_tenu_a_sa_passkey_entre_et_exporte(moteur, suspendre):
    """Le mot de passe seul lui reste refusé : la passkey est sa SEULE entrée."""
    email, appareil = _compte_a_passkey(moteur, "admin", exigible=True)
    suspendre()

    refus = _visiteur().post("/auth/login", json={"email": email, "password": MOT_DE_PASSE})
    assert refus.status_code == 403 and not _refusee_par_la_garde(refus)
    http = _visiteur()
    assert entrer(http, appareil).status_code == 200
    assert http.post("/admin/export-copropriete/verifier").status_code == 200


@pytest.mark.parametrize("champ", ["actif", "email_verifie"])
def test_un_compte_ferme_reste_refuse_par_la_meme_phrase(moteur, suspendre, champ):
    email, appareil = _compte_a_passkey(moteur, "admin")
    with Session(moteur) as s:
        user = s.exec(select(Utilisateur).where(Utilisateur.email == email)).one()
        setattr(user, champ, False)
        s.add(user)
        s.commit()
    avant = entrer(_visiteur(), appareil)
    assert avant.status_code == 403, "le témoin : refusé hors suspension"
    suspendre()

    pendant = entrer(_visiteur(), appareil)
    assert (pendant.status_code, pendant.json()) == (avant.status_code, avant.json())


def test_des_routes_des_passkeys_seule_la_connexion_s_ouvre():
    ouvertes = {
        geste for geste in suspension.OUVERTS_EN_SUSPENSION if geste[1].startswith("/auth/passkeys")
    }
    assert ouvertes == CONNEXION_PAR_PASSKEY


def test_toute_route_qui_ouvre_une_session_reste_ouverte():
    """Relevé dans le code : une voie de connexion neuve doit rejoindre la liste."""
    par_fonction = {
        (route.endpoint.__module__, route.endpoint.__name__): (methode, chemin)
        for methode, chemin, route in operations_montees(app)
        if hasattr(route, "endpoint")
    }
    voies = {
        par_fonction[("app." + module.removesuffix(".py").replace("/", "."), nom)]
        for module, nom in routes_qui_atteignent(ENTREES)
    }
    assert voies >= CONNEXION_PAR_PASSKEY | {("POST", "/auth/login"), ("POST", "/auth/refresh")}, (
        "le relevé ne voit plus les connexions connues"
    )
    oubliees = sorted(voies - set(suspension.OUVERTS_EN_SUSPENSION))
    assert oubliees == [], f"voies de connexion fermées par une suspension : {oubliees}"
