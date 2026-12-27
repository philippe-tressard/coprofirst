"""Après une réinitialisation, la personne dit ce qui ouvre encore son compte (#4231).

Rien ne se retire seul ; un courriel cite ce qui reste ; la réponse porte sur chaque ligne et
présente le mot de passe ; sans elle, le compte reste ouvert et la question se repose.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import passkey_admin
from app.auth.empreinte_jeton import empreinte
from app.auth.jwt import hash_password
from app.auth.moyens_d_entree import LISTE_CHANGEE
from app.main import app
from app.models.core import PasswordResetToken, Utilisateur
from app.models.identites import IdentiteExterne
from app.models.passkeys import Passkey
from app.utils import horloge
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_envois import rendre
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

ANCIEN, NEUF = "Mot-De-Passe-2026", "Neuf-Robuste-2026"


def _compte(moteur, *, passkeys: int = 1, google: bool = True, **champs) -> tuple[int, str]:
    with Session(moteur) as s:
        champs = {"hashed_password": hash_password(ANCIEN), "email_verifie": True} | champs
        user = compte(s, prefixe="moyens", **champs)
        for n in range(passkeys):
            s.add(
                Passkey(
                    utilisateur_id=user.id,
                    identifiant=f"id-{user.id}-{n}",
                    cle_publique="cle",
                    nom=f"téléphone {n + 1}",
                )
            )
        if google:
            s.add(IdentiteExterne(utilisateur_id=user.id, fournisseur="google", sujet="sujet"))
        s.commit()
        return user.id, user.email


def _reinitialiser(moteur, ident: int) -> None:
    with Session(moteur) as s:
        s.add(
            PasswordResetToken(
                user_id=ident,
                token=empreinte("jeton-d-essai"),
                expires_at=horloge.maintenant() + timedelta(hours=1),
            )
        )
        s.commit()
    r = TestClient(app).post(
        "/auth/reinitialiser-mot-de-passe",
        json={"token": "jeton-d-essai", "nouveau_mot_de_passe": NEUF},
    )
    assert r.status_code == 204, r.text


def _lignes(moteur, ident: int) -> tuple[list[dict], list[dict]]:
    with Session(moteur) as s:
        cles = s.exec(select(Passkey.id).where(Passkey.utilisateur_id == ident)).all()
        liens = s.exec(
            select(IdentiteExterne.id).where(IdentiteExterne.utilisateur_id == ident)
        ).all()
    return (
        [{"genre": "passkey", "id": i} for i in cles],
        [{"genre": "identite", "id": i} for i in liens],
    )


def _repondre(http, garder, retirer, mot_de_passe=NEUF):
    return http.post(
        "/auth/moyens-d-entree/revue",
        json={"mot_de_passe": mot_de_passe, "garder": garder, "retirer": retirer},
    )


def test_rien_ne_part_seul_et_la_question_reste_jusqu_a_la_reponse(moteur, courriels):  # noqa: F811
    ident, email = _compte(moteur)
    assert connecter(email, ANCIEN).get("/auth/me").json()["moyens_a_revoir"] is False
    _reinitialiser(moteur, ident)
    cles, liens = _lignes(moteur, ident)
    assert (len(cles), len(liens)) == (1, 1)
    assert [(code, a) for code, a, _ in courriels] == [("moyens_d_entree_avis", email)]
    _, corps = rendre(*courriels[0][::2])
    assert "téléphone 1" in corps and "Google" in corps

    #  Le compte sert, et la question se repose à chaque connexion.
    for _ in range(2):
        http = connecter(email, NEUF)
        assert http.get("/auth/me").json()["moyens_a_revoir"] is True
        assert http.get("/notifications").status_code == 200
    ailleurs = connecter(email, NEUF)

    r = _repondre(http, liens, cles)
    assert r.status_code == 200, r.text
    assert r.json()["moyens_a_revoir"] is False
    assert _lignes(moteur, ident) == ([], liens)
    assert http.get("/auth/me").status_code == 200
    assert ailleurs.get("/auth/me").status_code == 401


def test_tout_garder_repond_aussi(moteur):
    ident, email = _compte(moteur)
    _reinitialiser(moteur, ident)
    cles, liens = _lignes(moteur, ident)
    http = connecter(email, NEUF)
    assert _repondre(http, cles + liens, []).json()["moyens_a_revoir"] is False
    assert _lignes(moteur, ident) == (cles, liens)


def test_la_reponse_presente_le_mot_de_passe(moteur):
    ident, email = _compte(moteur)
    _reinitialiser(moteur, ident)
    cles, liens = _lignes(moteur, ident)
    http = connecter(email, NEUF)
    assert _repondre(http, cles + liens, [], ANCIEN).status_code == 400
    assert http.get("/auth/me").json()["moyens_a_revoir"] is True


def test_une_ligne_oubliee_doublee_ou_d_un_autre_refuse_tout(moteur):
    ident, email = _compte(moteur)
    autre, _ = _compte(moteur, google=False)
    _reinitialiser(moteur, ident)
    cles, liens = _lignes(moteur, ident)
    du_voisin, _ = _lignes(moteur, autre)
    http = connecter(email, NEUF)
    for garder, retirer in (
        (cles, []),
        (cles + liens, cles),
        (cles + liens, du_voisin),
        ([], []),
    ):
        r = _repondre(http, garder, retirer)
        assert (r.status_code, r.json()["detail"]) == (409, LISTE_CHANGEE)
    assert _lignes(moteur, ident) == (cles, liens)
    assert _lignes(moteur, autre)[0] == du_voisin


@pytest.mark.parametrize(
    "champs",
    [
        pytest.param({"hashed_password": None}, id="premier mot de passe"),
        pytest.param({"passkeys": 0, "google": False}, id="rien d'autre n'ouvre le compte"),
    ],
)
def test_aucune_question_quand_rien_n_est_a_reprendre(moteur, courriels, champs):  # noqa: F811
    ident, email = _compte(moteur, **champs)
    _reinitialiser(moteur, ident)
    assert connecter(email, NEUF).get("/auth/me").json()["moyens_a_revoir"] is False
    assert courriels == []


def test_retirer_au_profil_repond_a_la_question(moteur):
    ident, email = _compte(moteur, google=False)
    _reinitialiser(moteur, ident)
    http = connecter(email, NEUF)
    (cle,), _ = _lignes(moteur, ident)
    assert http.delete(f"/auth/passkeys/{cle['id']}").status_code == 204
    assert http.get("/auth/me").json()["moyens_a_revoir"] is False


def test_l_administrateur_tenu_a_sa_passkey_en_garde_une(moteur, monkeypatch):
    """Il entre par elle : on ouvre sa session directement, comme elle le ferait."""
    from app.models.core import RoleUtilisateur
    from tests.aides_http import session_ouverte

    monkeypatch.setattr(passkey_admin, "passkeys_offertes", lambda: True)
    ident, _ = _compte(
        moteur,
        passkeys=2,
        google=False,
        passkey_exigible=True,
        role=RoleUtilisateur.admin,
        roles_json="admin",
    )
    _reinitialiser(moteur, ident)
    http = session_ouverte(moteur, TestClient(app, base_url="https://testserver"), ident)
    cles, _ = _lignes(moteur, ident)
    r = _repondre(http, [], cles)
    assert (r.status_code, r.json()["detail"]) == (409, passkey_admin.DERNIERE_PASSKEY)
    assert _lignes(moteur, ident)[0] == cles
    assert _repondre(http, cles[:1], cles[1:]).status_code == 200
    with Session(moteur) as s:
        assert s.get(Utilisateur, ident).moyens_a_revoir is False
