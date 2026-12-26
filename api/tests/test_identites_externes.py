"""Entrer par Google ou Apple, lier son compte, s'inscrire sans mot de passe (#3775, lot 2).

Les parcours passent par HTTP, face à un fournisseur logiciel qui signe de vrais jetons
(`aides_oidc`). Ce que la suite tient, règle par règle (`auth/identites_externes`) :

- un compte lié s'ouvre ; un compte qui porte seulement la même ADRESSE, jamais ;
- une identité inconnue ouvre une inscription, sans mot de passe, en attente de validation ;
- une tentative sert une fois, dans l'onglet qui l'a commencée, pour son usage et son compte ;
- l'administrateur tenu à sa passkey le reste, le compte fermé aussi ;
- lier redemande le mot de passe et prévient par courriel ; retirer ferme les autres
  sessions, jamais le dernier moyen d'entrer ;
- sans réglage, ou en démo, aucun fournisseur n'existe.

Le protocole — chaque jeton faussé — est dans `test_oidc.py`.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import identites_externes as regles
from app.auth import oidc
from app.auth.jwt import hash_password
from app.config import get_settings
from app.main import app
from app.models.core import RefreshToken, Utilisateur
from app.models.identites import IdentiteExterne, TentativeExterne
from app.models.passkeys import Passkey
from app.utils import horloge
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_oidc import FauxFournisseur, entrer, lier

MOT_DE_PASSE = "Identite-Essai-1"
ADRESSE = "https://testserver"

INSCRIPTION = {
    "nom": "Essai",
    "prenom": "Camille",
    "email": "camille@exemple.test",
    "statut": "copropriétaire_résident",
    "consentement_rgpd": True,
}


@pytest.fixture
def faux(monkeypatch):
    return FauxFournisseur(monkeypatch)


@pytest.fixture
def http(moteur):
    return TestClient(app, base_url=ADRESSE)


def _compte(moteur, **champs) -> tuple[int, str]:
    with Session(moteur) as s:
        valeurs = {"hashed_password": hash_password(MOT_DE_PASSE), "email_verifie": True} | champs
        u = compte(s, prefixe="identite", **valeurs)
        return u.id, u.email


def _lie(moteur, user_id: int, fournisseur: str = "google", sujet: str = "sujet-essai-1") -> int:
    with Session(moteur) as s:
        lien = IdentiteExterne(utilisateur_id=user_id, fournisseur=fournisseur, sujet=sujet)
        s.add(lien)
        s.commit()
        return lien.id


def _compter(moteur, modele) -> int:
    with Session(moteur) as s:
        return len(s.exec(select(modele)).all())


# ── Entrer ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("fournisseur", ["google", "apple"])
def test_un_compte_lie_s_ouvre(moteur, http, faux, fournisseur):
    user_id, _ = _compte(moteur)
    _lie(moteur, user_id, fournisseur)
    r = entrer(http, faux, fournisseur)
    assert r.status_code == 200, r.text
    assert r.json()["utilisateur"]["id"] == user_id and r.json()["inscription"] is None
    assert http.get("/auth/me").json()["id"] == user_id
    assert http.get("/auth/identites").json()[0]["utilisee_le"] is not None


def test_la_meme_adresse_n_ouvre_ni_ne_lie_rien(moteur, http, faux):
    """La règle qui empêche de prendre le compte d'un autre par son adresse."""
    _, faux.email = _compte(moteur)
    entree = _inconnu(http, faux)
    assert entree["utilisateur"] is None and entree["inscription"]
    assert http.get("/auth/me").status_code == 401
    assert _compter(moteur, IdentiteExterne) == 0
    #  Et l'inscription qui s'ouvre se heurte à l'adresse déjà prise.
    assert _s_inscrire(http, entree, email=faux.email).status_code == 400


@pytest.mark.parametrize("champ", ["etat", "navigateur"])
def test_un_retour_d_ailleurs_n_ouvre_rien(moteur, http, faux, champ):
    user_id, _ = _compte(moteur)
    _lie(moteur, user_id)
    r = entrer(http, faux, **{champ: "autre"})
    assert (r.status_code, r.json()["detail"]) == (401, regles.REFUSEE)
    assert http.get("/auth/me").status_code == 401


def test_une_tentative_sert_une_fois(moteur, http, faux):
    user_id, _ = _compte(moteur)
    _lie(moteur, user_id)
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"}).json()
    retour = faux.identifier(depart)
    assert http.post("/auth/identites/connexion", json=retour).status_code == 200
    assert http.post("/auth/identites/connexion", json=retour).status_code == 401
    #  Une tentative présentée du mauvais onglet est brûlée aussi : pas de second essai.
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"}).json()
    retour = faux.identifier(depart)
    faussee = retour | {"navigateur": "autre"}
    assert http.post("/auth/identites/connexion", json=faussee).status_code == 401
    assert http.post("/auth/identites/connexion", json=retour).status_code == 401


def test_une_tentative_echue_ne_vaut_plus_et_part_au_tirage_suivant(moteur, http, faux):
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"}).json()
    with Session(moteur) as s:
        ligne = s.exec(select(TentativeExterne)).one()
        ligne.expire_le = horloge.maintenant() - timedelta(seconds=1)
        s.add(ligne)
        s.commit()
    r = http.post("/auth/identites/connexion", json=faux.identifier(depart))
    assert r.status_code == 401
    for _ in range(2):
        http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"})
        with Session(moteur) as s:
            for ligne in s.exec(select(TentativeExterne)).all():
                ligne.expire_le = horloge.maintenant() - timedelta(seconds=1)
                s.add(ligne)
            s.commit()
    assert _compter(moteur, TentativeExterne) == 1


def test_ce_que_garde_la_base_ne_permet_pas_de_revenir(moteur, http, faux):
    """L'état et le secret de l'onglet n'y sont que par leur empreinte."""
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"}).json()
    retour = faux.identifier(depart)
    with Session(moteur) as s:
        ligne = s.exec(select(TentativeExterne)).one()
        garde = {ligne.demande, ligne.navigateur}
    assert not garde & {retour["etat"], retour["navigateur"]}


@pytest.mark.parametrize("champs", [{"actif": False}, {"email_verifie": False}])
def test_le_compte_se_juge_comme_apres_un_mot_de_passe(moteur, http, faux, champs):
    user_id, email = _compte(moteur, **champs)
    _lie(moteur, user_id)
    r = entrer(http, faux)
    temoin = http.post("/auth/login", json={"email": email, "password": MOT_DE_PASSE})
    assert r.status_code == temoin.status_code == 403
    assert r.json()["detail"] == temoin.json()["detail"]


def test_l_administrateur_tenu_a_sa_passkey_le_reste(moteur, http, faux, monkeypatch):
    user_id, email = _compte(moteur, role="admin", passkey_exigible=True)
    _lie(moteur, user_id)
    with Session(moteur) as s:
        s.add(Passkey(utilisateur_id=user_id, identifiant="i", cle_publique="c", nom="n"))
        s.commit()
    r = entrer(http, faux)
    temoin = http.post("/auth/login", json={"email": email, "password": MOT_DE_PASSE})
    assert r.status_code == temoin.status_code >= 400
    assert http.get("/auth/me").status_code == 401


# ── S'inscrire ───────────────────────────────────────────────────────────────


def _s_inscrire(http, entree: dict, navigateur: str | None = None, **champs):
    prouvee = {"jeton": entree["inscription"], "navigateur": navigateur or entree["navigateur"]}
    return http.post("/auth/register", json=INSCRIPTION | {"identite_externe": prouvee} | champs)


def _inconnu(http, faux, fournisseur="google") -> dict:
    """Un parcours d'entrée dont l'identité n'est liée à rien, secret de l'onglet compris."""
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": fournisseur}).json()
    r = http.post("/auth/identites/connexion", json=faux.identifier(depart))
    return r.json() | {"navigateur": depart["navigateur"]}


def test_s_inscrire_sans_mot_de_passe_puis_entrer(moteur, http, faux, courriels):
    entree = _inconnu(http, faux)
    assert entree["email"] == faux.email
    r = _s_inscrire(http, entree)
    assert r.status_code == 201, r.text
    with Session(moteur) as s:
        user = s.exec(select(Utilisateur).where(Utilisateur.email == INSCRIPTION["email"])).one()
        #  Comme tout autre : validation du conseil, adresse à vérifier, consentement daté.
        assert (user.hashed_password, user.actif, user.email_verifie) == (None, False, False)
        lien = s.exec(select(IdentiteExterne)).one()
        assert (lien.utilisateur_id, lien.sujet) == (user.id, faux.sujet)
        user_id = user.id
        user.actif = user.email_verifie = True
        s.add(user)
        s.commit()
    assert entrer(http, faux).json()["utilisateur"]["id"] == user_id


def test_sans_identite_prouvee_le_mot_de_passe_est_exige(moteur, http, faux):
    assert http.post("/auth/register", json=INSCRIPTION).status_code == 400
    faussees = [
        {"inscription": "jeton-invente", "navigateur": "onglet"},
        _inconnu(http, faux) | {"navigateur": "autre"},
    ]
    for entree in faussees:
        r = _s_inscrire(http, entree)
        assert (r.status_code, r.json()["detail"]) == (400, regles.INSCRIPTION_ECHUE)
    assert _compter(moteur, Utilisateur) == 0


def test_une_inscription_refusee_garde_son_jeton_puis_ne_resert_pas(moteur, http, faux):
    entree = _inconnu(http, faux)
    assert _s_inscrire(http, entree, consentement_rgpd=False).status_code == 400
    assert _s_inscrire(http, entree).status_code == 201
    r = _s_inscrire(http, entree, email="autre@exemple.test")
    assert (r.status_code, r.json()["detail"]) == (400, regles.INSCRIPTION_ECHUE)


def test_une_tentative_ne_vaut_que_pour_son_usage(moteur, http, faux):
    """Le jeton d'inscription n'ouvre pas de session, un état ne tient pas lieu d'inscription."""
    entree = _inconnu(http, faux)
    corps = {"etat": entree["inscription"], "code": "c", "navigateur": entree["navigateur"]}
    assert http.post("/auth/identites/connexion", json=corps).status_code == 401
    depart = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"}).json()
    etat = faux.identifier(depart)["etat"]
    r = _s_inscrire(http, {"inscription": etat, "navigateur": depart["navigateur"]})
    assert r.status_code == 400


# ── Lier, voir, retirer ──────────────────────────────────────────────────────


def test_lier_previent_et_sert_a_entrer(moteur, http, faux, courriels):
    user_id, email = _compte(moteur)
    session = connecter(email, MOT_DE_PASSE)
    r = lier(session, faux, MOT_DE_PASSE)
    assert r.status_code == 201, r.text
    assert set(r.json()) == {"id", "fournisseur", "nom", "cree_le", "utilisee_le"}
    assert [(code, a) for code, a, _ in courriels] == [("identite_externe_ajoutee_avis", email)]
    assert entrer(http, faux).json()["utilisateur"]["id"] == user_id


def test_lier_redemande_le_mot_de_passe(moteur, faux):
    _, email = _compte(moteur)
    r = connecter(email, MOT_DE_PASSE).post(
        "/auth/identites/liaison/depart", json={"fournisseur": "google", "mot_de_passe": "Faux-1"}
    )
    assert r.status_code == 400 and _compter(moteur, TentativeExterne) == 0


def test_la_liaison_d_un_autre_ne_se_termine_pas_chez_moi(moteur, faux):
    """Un retour envoyé à quelqu'un ne lie pas MON Google à SON compte."""
    (_, un), (_, deux) = _compte(moteur), _compte(moteur)
    depart = connecter(un, MOT_DE_PASSE).post(
        "/auth/identites/liaison/depart",
        json={"fournisseur": "google", "mot_de_passe": MOT_DE_PASSE},
    )
    retour = faux.identifier(depart.json())
    r = connecter(deux, MOT_DE_PASSE).post("/auth/identites/liaison", json=retour)
    #  400, jamais 401 : la session est ouverte, un 401 ferait rejouer un retour déjà servi.
    assert (r.status_code, r.json()["detail"]) == (400, regles.LIAISON_REFUSEE)
    assert _compter(moteur, IdentiteExterne) == 0


def test_une_identite_un_compte_un_compte_une_identite_par_service(moteur, faux):
    (_, un), (_, deux) = _compte(moteur), _compte(moteur)
    premier, second = connecter(un, MOT_DE_PASSE), connecter(deux, MOT_DE_PASSE)
    assert lier(premier, faux, MOT_DE_PASSE).status_code == 201
    r = lier(second, faux, MOT_DE_PASSE)
    assert (r.status_code, r.json()["detail"]) == (409, regles.DEJA_LIEE_AILLEURS)
    faux.sujet = "sujet-essai-2"
    r = lier(premier, faux, MOT_DE_PASSE)
    assert (r.status_code, r.json()["detail"]) == (409, regles.DEJA_UN_LIEN)
    assert lier(premier, faux, MOT_DE_PASSE, "apple").status_code == 201


def test_retirer_ferme_les_autres_sessions(moteur, http, faux):
    user_id, email = _compte(moteur)
    lien = _lie(moteur, user_id)
    ici, ailleurs = connecter(email, MOT_DE_PASSE), connecter(email, MOT_DE_PASSE)
    assert ici.delete(f"/auth/identites/{lien}").status_code == 204
    assert ici.get("/auth/me").status_code == 200
    assert ailleurs.get("/auth/me").status_code == 401
    assert entrer(http, faux).json()["utilisateur"] is None


def test_le_lien_d_un_autre_ne_se_distingue_pas_d_un_absent(moteur, faux):
    (autre, _), (_, email) = _compte(moteur), _compte(moteur)
    lien = _lie(moteur, autre)
    session = connecter(email, MOT_DE_PASSE)
    refus = [session.delete(f"/auth/identites/{i}") for i in (lien, lien + 1000)]
    assert [r.status_code for r in refus] == [404, 404]
    assert refus[0].json() == refus[1].json()


def test_le_dernier_moyen_d_entrer_ne_se_retire_pas(moteur, http, faux):
    """Sans mot de passe : ni le seul lien, ni la seule passkey ; l'un des deux, oui."""
    user_id, _ = _compte(moteur, hashed_password=None)
    lien = _lie(moteur, user_id)
    assert entrer(http, faux).status_code == 200
    r = http.delete(f"/auth/identites/{lien}")
    assert (r.status_code, r.json()["detail"]) == (409, regles.DERNIER_MOYEN)
    with Session(moteur) as s:
        s.add(Passkey(utilisateur_id=user_id, identifiant="i", cle_publique="c", nom="n"))
        s.commit()
    assert http.delete(f"/auth/identites/{lien}").status_code == 204
    passkey = http.get("/auth/passkeys").json()[0]["id"]
    assert http.delete(f"/auth/passkeys/{passkey}").status_code == 409


# ── Désactivé par défaut ─────────────────────────────────────────────────────


def test_sans_reglage_aucun_fournisseur(moteur, http):
    assert http.get("/auth/identites/fournisseurs").json() == []
    r = http.post("/auth/identites/connexion/depart", json={"fournisseur": "google"})
    assert (r.status_code, r.json()["detail"]) == (404, oidc.INDISPONIBLE)


@pytest.mark.parametrize(
    ("retire", "reste"),
    [
        ("google_client_id", ["apple"]),
        ("google_client_secret", ["apple"]),
        ("apple_client_id", ["google"]),
        ("apple_id_cle", ["google"]),
        ("apple_cle", ["google"]),
    ],
)
def test_un_reglage_manquant_retire_le_fournisseur(http, faux, monkeypatch, retire, reste):
    servis = http.get("/auth/identites/fournisseurs").json()
    assert [f["code"] for f in servis] == ["google", "apple"]
    monkeypatch.setattr(get_settings(), retire, "")
    assert [f["code"] for f in http.get("/auth/identites/fournisseurs").json()] == reste


def test_rien_ne_part_de_la_demo(faux, monkeypatch):
    monkeypatch.setattr(oidc, "est_demo", lambda: True)
    assert oidc.fournisseurs() == {} and faux.appels == []


def test_une_session_ouverte_par_un_lien_est_une_session_ordinaire(moteur, http, faux):
    user_id, _ = _compte(moteur)
    _lie(moteur, user_id)
    entrer(http, faux)
    with Session(moteur) as s:
        assert len(s.exec(select(RefreshToken).where(RefreshToken.user_id == user_id)).all()) == 1
    assert http.post("/auth/refresh").status_code == 200
