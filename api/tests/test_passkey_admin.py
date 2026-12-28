"""La passkey de l'administrateur inscrit après le lot 1b, de bout en bout (#3775).

## Ce que la suite tient

Arbitré le 20/12/2026 : un compte créé après la livraison (`passkey_exigible`) qui porte le
rôle Admin présente sa passkey à chaque connexion ; tout autre compte n'a aucune contrainte
nouvelle. Récupération choisie le 21/12/2026 : un lien par courriel, sur la preuve du mot
de passe, qui retire les passkeys.

- sans passkey, le mot de passe ouvre une session RESTREINTE à l'enregistrement ;
- avec une passkey, le mot de passe seul est refusé, la passkey ouvre la session ;
- la dernière passkey ne se retire pas ;
- le lien de secours ne part que sur le bon mot de passe, ne sert qu'une fois, retire les
  passkeys et ferme les sessions ;
- un compte d'avant, un compte sans rôle Admin, une adresse sans passkeys : rien ne change.
"""

from __future__ import annotations

from functools import partial
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import passkey_admin, passkeys
from app.auth.jwt import hash_password
from app.auth.origine_session import APP
from app.main import app
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.passkeys import Passkey
from tests.aides_appareils import jeton_de_tv
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_http import client_http, connecter, session_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_passkeys import Appareil, enregistrer, entrer, origine
from tests.aides_sources import appelants

pytestmark = pytest.mark.avec_base

MOT_DE_PASSE = "Passkey-Admin-1"
ADRESSE = "https://testserver"
MOTIF = "passkey_a_enregistrer"
CODE_CONNEXION = "passkey_exigee_a_la_connexion"
#: Une route d'administration que la session restreinte refuse, puis que la passkey ouvre.
LECTURE = "/admin/utilisateurs"

_connecter = partial(connecter, mot_de_passe=MOT_DE_PASSE)
_enregistrer = partial(enregistrer, mot_de_passe=MOT_DE_PASSE)


def _compte(moteur, *, exigible: bool = True, roles: str = "admin") -> str:
    with Session(moteur) as s:
        return compte(
            s,
            prefixe="admin-passkey",
            hashed_password=hash_password(MOT_DE_PASSE),
            email_verifie=True,
            roles_json=roles,
            passkey_exigible=exigible,
        ).email


def _visiteur() -> TestClient:
    return TestClient(app, base_url=ADRESSE)


def _connexion(email: str):
    return _visiteur().post("/auth/login", json={"email": email, "password": MOT_DE_PASSE})


def _nombre_de_passkeys(moteur, email: str) -> int:
    with Session(moteur) as s:
        user = s.exec(select(Utilisateur).where(Utilisateur.email == email)).one()
        return len(s.exec(select(Passkey).where(Passkey.utilisateur_id == user.id)).all())


def _admin_avec_passkey(moteur) -> tuple[str, Appareil, TestClient]:
    email = _compte(moteur)
    http = _connecter(email)
    appareil = Appareil(origine())
    _enregistrer(http, appareil)
    return email, appareil, http


# ── Premier temps : aucune passkey, une session restreinte ────────────────────


def test_sans_passkey_le_mot_de_passe_n_ouvre_que_l_enregistrement(moteur, courriels):
    email = _compte(moteur)
    http = _connecter(email)
    moi = http.get("/auth/me").json()
    assert moi["passkey_exigee"] and moi["passkey_a_enregistrer"]
    refus = http.get(LECTURE)
    assert refus.status_code == 403 and refus.json()["detail"]["code"] == MOTIF, refus.text
    assert http.get("/auth/passkeys").status_code == 200

    _enregistrer(http, Appareil(origine()))
    assert http.get(LECTURE).status_code == 200, "la passkey enregistrée ouvre la même session"
    assert not http.get("/auth/me").json()["passkey_a_enregistrer"]


def test_la_passkey_enregistree_ferme_les_autres_sessions_du_compte(moteur, courriels):
    """Ouvertes par le mot de passe seul, elles ne suffisent plus ; celle qui enregistre reste."""
    email = _compte(moteur)
    http, autre = _connecter(email), _connecter(email)
    _enregistrer(http, Appareil(origine()))
    assert autre.post("/auth/refresh").status_code == 401
    assert http.post("/auth/refresh").status_code == 200

    #  Une seconde passkey n'y change rien : les sessions ouvertes depuis l'ont présentée.
    appareil, ailleurs = Appareil(origine()), _visiteur()
    _enregistrer(http, appareil, libelle="ordinateur")
    assert entrer(ailleurs, appareil).status_code == 200
    _enregistrer(http, Appareil(origine()), libelle="tablette")
    assert ailleurs.post("/auth/refresh").status_code == 200


def test_le_role_admin_ferme_les_sessions_d_un_compte_qui_a_sa_passkey(moteur, courriels):
    """Et ses TV restent : la personne n'a pas changé."""
    email = _compte(moteur, roles="propriétaire")
    http = _connecter(email)
    _enregistrer(http, Appareil(origine()))
    tv = TestClient(app, headers={"Authorization": f"Bearer {jeton_de_tv(moteur, http)}"})
    admin, moi = client_http(moteur, RoleUtilisateur.admin)
    session_ouverte(moteur, admin, moi, APP)
    with Session(moteur) as s:
        ident = s.exec(select(Utilisateur).where(Utilisateur.email == email)).one().id

    r = admin.post(f"/admin/utilisateurs/{ident}/ajouter-role", json={"role": "admin"})
    assert r.status_code == 200, r.text
    assert http.post("/auth/refresh").status_code == 401
    assert tv.get("/notifications").status_code == 200


def test_une_passkey_facultative_ne_ferme_rien(moteur, courriels):
    """Le compte garde son mot de passe et ses sessions."""
    email = _compte(moteur, roles="propriétaire")
    http, autre = _connecter(email), _connecter(email)
    _enregistrer(http, Appareil(origine()))
    assert autre.post("/auth/refresh").status_code == 200
    assert _connexion(email).status_code == 200


# ── Deuxième temps : la passkey à chaque connexion ────────────────────────────


def test_avec_une_passkey_le_mot_de_passe_seul_est_refuse(moteur):
    email, appareil, _ = _admin_avec_passkey(moteur)
    r = _connexion(email)
    assert r.status_code == 403 and r.json()["code"] == CODE_CONNEXION, r.text
    assert "refresh_token" not in r.cookies, "un refus n'ouvre aucune session"
    assert isinstance(r.json()["detail"], str), "les apps en circulation lisent une phrase"

    visiteur = _visiteur()
    assert entrer(visiteur, appareil).status_code == 200
    assert visiteur.get(LECTURE).status_code == 200


def test_un_mot_de_passe_faux_reste_le_refus_ordinaire(moteur):
    email, _, _ = _admin_avec_passkey(moteur)
    r = _visiteur().post("/auth/login", json={"email": email, "password": "Pas-Le-Bon-1"})
    assert r.status_code == 401, "l'exigence ne se lit qu'après la preuve du mot de passe"


def test_la_derniere_passkey_ne_se_retire_pas(moteur):
    _, _, http = _admin_avec_passkey(moteur)
    seconde = _enregistrer(http, Appareil(origine()), libelle="ordinateur")
    premiere = next(p for p in http.get("/auth/passkeys").json() if p["id"] != seconde["id"])
    assert http.delete(f"/auth/passkeys/{seconde['id']}").status_code == 204
    r = http.delete(f"/auth/passkeys/{premiere['id']}")
    assert r.status_code == 409, r.text


# ── Qui n'est pas concerné ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "exigible, roles",
    [(False, "admin"), (True, "résident,conseil_syndical"), (True, "résident,operateur")],
    ids=["compte d'avant", "conseil syndical", "opérateur sans Admin"],
)
def test_un_compte_non_concerne_ne_voit_rien_changer(moteur, exigible, roles):
    email = _compte(moteur, exigible=exigible, roles=roles)
    http = _connecter(email)
    _enregistrer(http, Appareil(origine()))
    assert _connexion(email).status_code == 200, "le mot de passe ouvre toujours sa session"
    moi = http.get("/auth/me").json()
    assert not moi["passkey_exigee"] and not moi["passkey_a_enregistrer"]
    une_seule = http.get("/auth/passkeys").json()[0]["id"]
    assert http.delete(f"/auth/passkeys/{une_seule}").status_code == 204


@pytest.mark.parametrize("cause", ["adresse sans passkeys", "démo"])
def test_sans_passkeys_possibles_la_regle_se_suspend(moteur, monkeypatch, cause):
    """Sur une adresse qui n'a pas de passkeys, ou en démo, l'administrateur serait
    enfermé dehors : la règle ne vaut que là où une passkey peut servir."""
    email, _, _ = _admin_avec_passkey(moteur)
    if cause == "démo":
        monkeypatch.setattr("app.auth.passkey_admin.est_demo", lambda: True)
    else:

        def _indisponible():
            raise HTTPException(409, passkeys.INDISPONIBLES)

        monkeypatch.setattr(passkeys, "domaine", _indisponible)
    assert _connexion(email).status_code == 200


# ── Troisième temps : le lien de secours ──────────────────────────────────────


def _jeton_envoye(courriels) -> str:
    (code, _, contexte), *_ = courriels
    assert code == "passkeys_lien_de_secours"
    return parse_qs(urlsplit(contexte["lien"]).query)["jeton"][0]


def _demander(email: str, mot_de_passe: str = MOT_DE_PASSE):
    return _visiteur().post(
        "/auth/passkeys/secours", json={"email": email, "mot_de_passe": mot_de_passe}
    )


def test_le_lien_de_secours_retire_les_passkeys_et_ferme_les_sessions(moteur, courriels):
    email, _, ancienne = _admin_avec_passkey(moteur)
    courriels.clear()
    assert _demander(email).status_code == 204
    assert [a for _, a, _ in courriels] == [email], "le lien part à l'adresse du compte seule"
    jeton = _jeton_envoye(courriels)

    servi = _visiteur().post("/auth/passkeys/secours/servir", json={"jeton": jeton})
    assert servi.status_code == 204, servi.text
    assert _nombre_de_passkeys(moteur, email) == 0
    assert ancienne.get("/auth/me").status_code == 401, "les sessions ouvertes sont fermées"

    rejeu = _visiteur().post("/auth/passkeys/secours/servir", json={"jeton": jeton})
    assert rejeu.status_code == 400, "le lien ne sert qu'une fois"
    #  Retour au premier temps : le mot de passe ouvre l'enregistrement d'une passkey neuve.
    assert _connecter(email).get("/auth/me").json()["passkey_a_enregistrer"]


def test_le_lien_de_secours_exige_le_mot_de_passe(moteur, courriels):
    email, _, _ = _admin_avec_passkey(moteur)
    courriels.clear()
    assert _demander(email, "Pas-Le-Bon-1").status_code == 401
    assert _demander("personne@exemple.test").status_code == 401
    assert courriels == []


def test_un_compte_non_concerne_ne_recoit_aucun_lien(moteur, courriels):
    email = _compte(moteur, exigible=False)
    _enregistrer(_connecter(email), Appareil(origine()))
    courriels.clear()
    assert _demander(email).status_code == 204, "la réponse ne dit rien du compte"
    assert courriels == []


def test_le_lien_tombe_avec_un_mot_de_passe_change(moteur, courriels):
    email, _, http = _admin_avec_passkey(moteur)
    courriels.clear()
    _demander(email)
    jeton = _jeton_envoye(courriels)
    with Session(moteur) as s:
        user = s.exec(select(Utilisateur).where(Utilisateur.email == email)).one()
        user.hashed_password = hash_password("Un-Autre-Secret-2")
        s.add(user)
        s.commit()
    r = _visiteur().post("/auth/passkeys/secours/servir", json={"jeton": jeton})
    assert r.status_code == 400
    assert _nombre_de_passkeys(moteur, email) == 1


@pytest.mark.parametrize("jeton", ["", "pas-un-jeton", "a.b.c"])
def test_un_lien_illisible_est_refuse(moteur, jeton):
    r = _visiteur().post("/auth/passkeys/secours/servir", json={"jeton": jeton})
    assert r.status_code == 400


# ── Qui naît concerné ─────────────────────────────────────────────────────────


def test_l_inscription_pose_le_drapeau_sur_le_compte_neuf(moteur):
    corps = {
        "email": "inscrit-passkey@exemple.test",
        "password": MOT_DE_PASSE,
        "nom": "Nom",
        "prenom": "Prénom",
        "consentement_rgpd": True,
    }
    assert _visiteur().post("/auth/register", json=corps).status_code == 201
    with Session(moteur) as s:
        user = s.exec(select(Utilisateur).where(Utilisateur.email == corps["email"])).one()
        assert user.passkey_exigible


# ── La source : qui ouvre une session sur un mot de passe pose la question ────


def test_qui_ouvre_une_session_pose_la_question_de_la_passkey():
    """Toute fonction de `app/` qui appelle `ouvrir_session` appelle
    `exiger_passkey_a_la_connexion` — sauf le renouvellement (la session est déjà
    ouverte), l'entrée par passkey (elle EST la preuve) et l'échange du code de l'app, que
    seule une passkey fait remettre (test suivant, #3905)."""
    dispensees = {
        ("routers/auth.py", "refresh"),
        ("routers/auth_passkeys.py", "entrer_par_passkey"),
        ("auth/remise_app.py", "echanger"),
    }
    vues = appelants("ouvrir_session")
    fautives = [
        cle
        for cle, appels in vues.items()
        if cle not in dispensees and "exiger_passkey_a_la_connexion" not in appels
    ]
    assert not fautives, f"ouvrent une session sans demander la passkey : {fautives}"
    assert dispensees <= vues.keys(), "une dispense déclarée n'ouvre plus de session"


def test_le_code_de_l_app_ne_se_remet_que_contre_une_passkey():
    """La raison de la dispense d'`echanger` : UNE fonction crée un code, et elle éprouve
    une passkey. Un code remis autrement passerait à côté de l'exigence."""
    vues = appelants("CodeConnexionApp")
    assert set(vues) == {("auth/remise_app.py", "remettre")}
    assert "eprouver" in vues[("auth/remise_app.py", "remettre")]


def test_le_site_reconnait_le_meme_motif():
    """Le site en tient une copie (front et API ne partagent aucun fichier, #335) : elle doit
    être celle-ci, sinon le refus n'y mène plus à l'enregistrement."""
    source = (
        Path(__file__).resolve().parents[2] / "front" / "src" / "lib" / "passkey-obligatoire.ts"
    ).read_text(encoding="utf-8")
    copie = re.search(r"MOTIF_PASSKEY_A_ENREGISTRER = '([^']+)'", source)
    assert copie, "le site ne déclare plus MOTIF_PASSKEY_A_ENREGISTRER — cas zéro"
    assert copie.group(1) == passkey_admin.MOTIF == MOTIF
