"""Donner un rôle d'administration : le mot de passe de qui agit, et un avis à tous (#4231).

- une session du SITE, ou d'origine inconnue, présente le mot de passe ;
- une session d'APP passe sans lui — les versions publiées ne l'envoient pas — et le voit jugé
  dès qu'elle l'envoie ;
- l'origine se fixe à la connexion : un renouvellement ne la change pas ;
- chaque administrateur et la personne reçoivent un courriel, un seul.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.jwt import hash_password
from app.auth.origine_session import APP, SITE, origine_de_la_connexion
from app.auth.preuve_identite import MOT_DE_PASSE_ATTENDU
from app.auth.session_ouverte import ouvrir_session
from app.main import app
from app.models.core import RefreshToken, RoleUtilisateur, Utilisateur
from app.utils.mots_de_passe import MOT_DE_PASSE_INCORRECT
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_envois import rendre
from tests.aides_http import client_http, session_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_sources import appelants

MDP = "Mot-De-Passe-2026"


def _admin(moteur, origine: str | None):
    http, moi = client_http(
        moteur, RoleUtilisateur.admin, hashed_password=hash_password(MDP), email_verifie=True
    )
    return session_ouverte(moteur, http, moi, origine), moi


def _cible(moteur, **champs) -> int:
    with Session(moteur) as s:
        return compte(s, prefixe="cible", roles_json="propriétaire", **champs).id


def _donner(http, cible: int, role: str = "admin", **corps):
    return http.post(f"/admin/utilisateurs/{cible}/ajouter-role", json={"role": role, **corps})


def _est_admin(moteur, ident: int) -> bool:
    with Session(moteur) as s:
        return s.get(Utilisateur, ident).has_role(RoleUtilisateur.admin)


@pytest.mark.parametrize("origine", [SITE, None])
def test_le_site_et_une_origine_inconnue_presentent_le_mot_de_passe(moteur, origine):
    http, _ = _admin(moteur, origine)
    cible = _cible(moteur)
    for corps, motif in (
        ({}, MOT_DE_PASSE_ATTENDU),
        ({"mot_de_passe_actuel": "Un-Autre-2026"}, MOT_DE_PASSE_INCORRECT),
    ):
        r = _donner(http, cible, **corps)
        assert (r.status_code, r.json()["detail"]) == (400, motif)
        assert not _est_admin(moteur, cible)
    assert _donner(http, cible, mot_de_passe_actuel=MDP).status_code == 200
    assert _est_admin(moteur, cible)


def test_une_session_d_app_passe_sans_lui_et_le_voit_juge_s_il_est_envoye(moteur):
    http, _ = _admin(moteur, APP)
    cible = _cible(moteur)
    r = _donner(http, cible, mot_de_passe_actuel="Un-Autre-2026")
    assert (r.status_code, r.json()["detail"]) == (400, MOT_DE_PASSE_INCORRECT)
    assert _donner(http, cible).status_code == 200


def test_le_conseil_syndical_se_donne_sans_mot_de_passe(moteur):
    http, _ = _admin(moteur, SITE)
    assert _donner(http, _cible(moteur), "conseil_syndical").status_code == 200


def test_la_liste_dit_quels_roles_le_demandent(moteur):
    http, _ = _admin(moteur, SITE)
    servis = http.get("/admin/utilisateurs").json()[0]["gestes_roles"]
    assert servis["sous_preuve"] == ["admin", "operateur"]


@pytest.mark.parametrize(
    ("entetes", "attendue"), [({"Origin": "https://testserver"}, SITE), ({}, APP)]
)
def test_l_origine_se_lit_a_la_connexion_et_survit_au_renouvellement(moteur, entetes, attendue):
    with Session(moteur) as s:
        email = compte(
            s, prefixe="cx", hashed_password=hash_password(MDP), email_verifie=True
        ).email
    http = TestClient(app, base_url="https://testserver")
    r = http.post("/auth/login", json={"email": email, "password": MDP}, headers=entetes)
    assert r.status_code == 200, r.text
    #  Le renouvellement arrive avec l'en-tête CONTRAIRE : il ne décide de rien.
    contraires = {} if entetes else {"Origin": "https://testserver"}
    assert http.post("/auth/refresh", headers=contraires).status_code == 200
    with Session(moteur) as s:
        assert list(s.exec(select(RefreshToken.origine))) == [attendue, attendue]


@pytest.mark.parametrize(
    ("voie", "entetes", "attendue"),
    [
        ("/auth/login", [], APP),
        ("/auth/passkeys/connexion", [], APP),
        ("/auth/passkeys/connexion", [(b"origin", b"null")], SITE),
        #  Aucune app n'entre par là : sans en-tête, c'est encore le site.
        ("/auth/identites/connexion", [], SITE),
        ("/auth/refresh", [], SITE),
    ],
)
def test_une_app_ne_se_deduit_que_sur_ses_voies(voie, entetes, attendue):
    assert voie in app.openapi()["paths"]
    route = SimpleNamespace(path=voie)
    requete = Request({"type": "http", "headers": entetes, "route": route})
    assert origine_de_la_connexion(requete) == attendue


def test_chaque_ouverture_de_session_dit_son_origine():
    """L'argument est obligatoire ; ce qu'il vaut se décide à un seul endroit, sauf l'échange du
    code d'une app et le renouvellement, qui recopie."""
    import ast

    from tests.aides_sources import APP as RACINE

    vues = []
    for module in {m for m, _ in appelants("ouvrir_session")}:
        for noeud in ast.walk(ast.parse((RACINE / module).read_text(encoding="utf-8"))):
            if isinstance(noeud, ast.Call) and getattr(noeud.func, "id", "") == "ouvrir_session":
                vues += [ast.unparse(k.value) for k in noeud.keywords if k.arg == "origine"]
    decidee = "origine_de_la_connexion(request)"
    assert sorted(vues) == sorted(["APP", "stored.origine", decidee, decidee, decidee])
    with pytest.raises(TypeError, match="origine"):
        ouvrir_session(None, None, None)


def test_un_courriel_par_administrateur_et_un_a_la_personne(moteur, courriels):  # noqa: F811
    http, moi = _admin(moteur, APP)
    with Session(moteur) as s:
        autre = compte(s, prefixe="autre", roles_json="admin", role=RoleUtilisateur.admin).email
        compte(s, prefixe="voisin", roles_json="propriétaire")
        moi_email = s.get(Utilisateur, moi).email
    cible = _cible(moteur)
    assert _donner(http, cible).status_code == 200
    with Session(moteur) as s:
        cible_email = s.get(Utilisateur, cible).email
    assert sorted(a for _, a, _ in courriels) == sorted([moi_email, autre, cible_email])
    assert {code for code, _, _ in courriels} == {"role_donne_avis"}
    objet, corps = rendre("role_donne_avis", courriels[0][2])
    assert "Administrateur" in objet or "Admin" in objet
    assert "vient de donner le rôle" in corps
