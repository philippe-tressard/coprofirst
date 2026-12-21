"""Les passkeys d'un compte, de bout en bout (#3775).

## Ce que la suite tient

Une passkey S'AJOUTE au mot de passe — rien n'est obligatoire, et le mot de passe ouvre
toujours la session (arbitré le 20/12/2026). Les parcours passent par HTTP, avec un
appareil logiciel (`aides_passkeys.Appareil`) qui fabrique de VRAIES réponses WebAuthn :
c'est la bibliothèque qui les vérifie, comme en production. Chaque refus est éprouvé par
la réponse faussée qui passerait si le serveur cessait de poser la question.

- enregistrer redemande le mot de passe, et prévient par courriel ;
- entrer par passkey ouvre la même session que le mot de passe, sans adresse saisie ;
- un défi sert une fois, pour un usage, pour un compte ;
- le compte se juge après la preuve, comme à la connexion par mot de passe ;
- retirer ferme les autres sessions, et la passkey d'un autre ne se distingue pas d'une
  passkey absente.
"""

from __future__ import annotations

import ast
from functools import partial
from urllib.parse import urlsplit

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import contexte
from app.auth import passkeys
from app.auth.jwt import hash_password
from app.config import get_settings
from app.main import app
from app.models.core import Utilisateur
from app.models.passkeys import DefiPasskey, Passkey
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_passkeys import Appareil
from tests.aides_sources import modules_app

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

MOT_DE_PASSE = "Passkey-Essai-1"
ADRESSE = "https://testserver"


def _origine() -> str:
    morceaux = urlsplit(get_settings().origin)
    return f"{morceaux.scheme}://{morceaux.netloc}"


def _compte(moteur, **champs) -> tuple[int, str]:
    with Session(moteur) as s:
        valeurs = {"hashed_password": hash_password(MOT_DE_PASSE), "email_verifie": True}
        valeurs.update(champs)
        u = compte(s, prefixe="passkey", **valeurs)
        return u.id, u.email


_connecter = partial(connecter, mot_de_passe=MOT_DE_PASSE)


def _enregistrer(http: TestClient, appareil: Appareil, libelle: str = "téléphone") -> dict:
    options = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE})
    assert options.status_code == 200, options.text
    r = http.post(
        "/auth/passkeys", json={"nom": libelle, "reponse": appareil.creer(options.json())}
    )
    assert r.status_code == 201, r.text
    return r.json()


def _defi_de_connexion(http: TestClient) -> dict:
    r = http.post("/auth/passkeys/connexion/defi")
    assert r.status_code == 200, r.text
    return r.json()


def _visiteur() -> TestClient:
    return TestClient(app, base_url=ADRESSE)


# ── Enregistrer ───────────────────────────────────────────────────────────────


def test_une_passkey_s_enregistre_puis_ouvre_la_meme_session_que_le_mot_de_passe(moteur, courriels):
    identifiant, email = _compte(moteur)
    appareil = Appareil(_origine())
    lue = _enregistrer(_connecter(email), appareil, libelle="  mon téléphone  ")
    assert lue["nom"] == "mon téléphone" and lue["utilisee_le"] is None
    assert set(lue) == {"id", "nom", "cree_le", "utilisee_le"}, (
        "La lecture d'une passkey ne rend ni sa clé ni son identifiant."
    )

    visiteur = _visiteur()
    r = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(visiteur))},
    )
    assert r.status_code == 200, r.text
    assert r.json()["id"] == identifiant
    assert visiteur.get("/auth/me").json()["email"] == email
    assert visiteur.cookies["refresh_token"], "la session se renouvelle comme les autres"

    with Session(moteur) as s:
        passkey = s.exec(select(Passkey)).one()
        assert passkey.utilisee_le is not None and passkey.compteur == 1
        #  L'activité du compte se marque comme au mot de passe : qui n'entre que par
        #  passkey ne passe pas pour inactif (purge des comptes, #1580).
        assert s.get(Utilisateur, identifiant).derniere_connexion is not None


def test_le_mot_de_passe_ouvre_toujours_la_session_d_un_compte_qui_a_une_passkey(moteur):
    _, email = _compte(moteur)
    _enregistrer(_connecter(email), Appareil(_origine()))
    assert _connecter(email).get("/auth/me").status_code == 200


def test_l_ajout_previent_la_personne_par_courriel(moteur, courriels):
    _, email = _compte(moteur)
    _enregistrer(_connecter(email), Appareil(_origine()), libelle="poste du bureau")
    assert [(code, a) for code, a, _ in courriels] == [("passkey_ajoutee_avis", email)]
    assert courriels[0][2]["passkey_nom"] == "poste du bureau"


def test_sans_le_mot_de_passe_aucun_defi_d_enregistrement(moteur):
    _, email = _compte(moteur)
    http = _connecter(email)
    r = http.post("/auth/passkeys/defi", json={"mot_de_passe": "pas-le-bon"})
    assert r.status_code == 400
    with Session(moteur) as s:
        assert not s.exec(select(DefiPasskey)).all()


def test_un_defi_d_enregistrement_ne_vaut_que_pour_le_compte_qui_l_a_demande(moteur):
    _, premier = _compte(moteur)
    _, second = _compte(moteur)
    options = _connecter(premier).post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE})
    reponse = Appareil(_origine()).creer(options.json())
    r = _connecter(second).post("/auth/passkeys", json={"nom": "Volée", "reponse": reponse})
    assert r.status_code == 400
    with Session(moteur) as s:
        assert not s.exec(select(Passkey)).all()
        assert not s.exec(select(DefiPasskey)).all(), "un défi présenté est consommé"


def test_une_reponse_d_enregistrement_ne_sert_qu_une_fois(moteur):
    _, email = _compte(moteur)
    http = _connecter(email)
    options = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE}).json()
    reponse = Appareil(_origine()).creer(options)
    assert http.post("/auth/passkeys", json={"nom": "Une", "reponse": reponse}).status_code == 201
    assert http.post("/auth/passkeys", json={"nom": "Deux", "reponse": reponse}).status_code == 400


@pytest.mark.parametrize(
    "appareil, origine",
    [
        (Appareil("https://hameconnage.example"), None),
        (Appareil("", verifie_la_personne=False), "origine-du-site"),
    ],
    ids=["autre-origine", "personne-non-verifiee"],
)
def test_un_enregistrement_fausse_est_refuse(moteur, appareil, origine):
    _, email = _compte(moteur)
    http = _connecter(email)
    options = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE}).json()
    reponse = appareil.creer(options, origine=_origine() if origine else None)
    assert (
        http.post("/auth/passkeys", json={"nom": "Fausse", "reponse": reponse}).status_code == 400
    )
    with Session(moteur) as s:
        assert not s.exec(select(Passkey)).all()


def test_une_passkey_deja_enregistree_ne_s_enregistre_pas_une_seconde_fois(moteur):
    """Le même identifiant présenté à un second défi — par le même compte ou un autre :
    un refus propre, jamais une erreur d'unicité de la base."""
    _, premier = _compte(moteur)
    _, second = _compte(moteur)
    appareil = Appareil(_origine())
    _enregistrer(_connecter(premier), appareil)
    identifiant = appareil.cles[0].identifiant
    for email in (premier, second):
        http = _connecter(email)
        options = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE}).json()
        options["excludeCredentials"] = []  # un appareil qui n'en tiendrait pas compte
        reponse = appareil.creer(options, identifiant=identifiant)
        r = http.post("/auth/passkeys", json={"nom": "double", "reponse": reponse})
        assert r.status_code == 400, r.text
    with Session(moteur) as s:
        assert len(s.exec(select(Passkey)).all()) == 1


def test_un_compte_ne_depasse_pas_le_plafond_de_passkeys(moteur, monkeypatch):
    monkeypatch.setattr(passkeys, "PLAFOND_PAR_COMPTE", 1)
    _, email = _compte(moteur)
    http = _connecter(email)
    _enregistrer(http, Appareil(_origine()))
    r = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE})
    assert r.status_code == 409


# ── Entrer ────────────────────────────────────────────────────────────────────


def _appareil_enregistre(moteur, **champs) -> tuple[Appareil, int, str]:
    identifiant, email = _compte(moteur, **champs)
    appareil = Appareil(_origine())
    _enregistrer(_connecter(email), appareil)
    return appareil, identifiant, email


def test_une_reponse_de_connexion_ne_sert_qu_une_fois(moteur):
    appareil, _, _ = _appareil_enregistre(moteur)
    visiteur = _visiteur()
    reponse = appareil.presenter(_defi_de_connexion(visiteur))
    assert visiteur.post("/auth/passkeys/connexion", json={"reponse": reponse}).status_code == 200
    rejeu = _visiteur().post("/auth/passkeys/connexion", json={"reponse": reponse})
    assert rejeu.status_code == 401, (
        "Une réponse captée se rejoue : le défi n'est pas à usage unique."
    )


def test_une_passkey_synchronisee_dont_le_compteur_reste_a_zero_entre_a_chaque_fois(moteur):
    """Les passkeys synchronisées (trousseau iCloud, gestionnaire de Google) signent
    toujours avec un compteur nul : le refuser fermerait la porte dès la seconde fois."""
    _, email = _compte(moteur)
    appareil = Appareil(_origine(), compte_les_signatures=False)
    _enregistrer(_connecter(email), appareil)
    for _ in range(2):
        visiteur = _visiteur()
        r = visiteur.post(
            "/auth/passkeys/connexion",
            json={"reponse": appareil.presenter(_defi_de_connexion(visiteur))},
        )
        assert r.status_code == 200, r.text


def test_un_defi_d_enregistrement_n_ouvre_pas_de_session(moteur):
    appareil, _, email = _appareil_enregistre(moteur)
    options = _connecter(email).post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE})
    reponse = appareil.presenter({"rpId": options.json()["rp"]["id"], **options.json()})
    assert (
        _visiteur().post("/auth/passkeys/connexion", json={"reponse": reponse}).status_code == 401
    )


@pytest.mark.parametrize(
    "fausser",
    [
        lambda appareil, options: appareil.presenter(
            options, signer_avec=ec.generate_private_key(ec.SECP256R1())
        ),
        lambda appareil, options: appareil.presenter(
            options, origine="https://hameconnage.example"
        ),
        lambda appareil, options: Appareil(
            appareil.origine, verifie_la_personne=False, cles=appareil.cles
        ).presenter(options),
        lambda appareil, options: {**appareil.presenter(options), "id": "inconnue"},
    ],
    ids=["signature-d-une-autre-cle", "autre-origine", "personne-non-verifiee", "passkey-inconnue"],
)
def test_une_connexion_faussee_est_refusee_sans_dire_pourquoi(moteur, fausser):
    appareil, _, _ = _appareil_enregistre(moteur)
    visiteur = _visiteur()
    r = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": fausser(appareil, _defi_de_connexion(visiteur))},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == passkeys.NON_RECONNUE
    assert "access_token" not in visiteur.cookies


@pytest.mark.parametrize(
    "etat", [{"actif": False}, {"email_verifie": False}], ids=["en-attente", "adresse-a-verifier"]
)
def test_le_compte_se_juge_apres_la_preuve_comme_au_mot_de_passe(moteur, etat):
    appareil, identifiant, email = _appareil_enregistre(moteur)
    with Session(moteur) as s:
        u = s.get(Utilisateur, identifiant)
        for champ, valeur in etat.items():
            setattr(u, champ, valeur)
        s.add(u)
        s.commit()
    visiteur = _visiteur()
    par_passkey = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(visiteur))},
    )
    par_mot_de_passe = _visiteur().post(
        "/auth/login", json={"email": email, "password": MOT_DE_PASSE}
    )
    assert par_passkey.status_code == par_mot_de_passe.status_code == 403
    assert par_passkey.json()["detail"] == par_mot_de_passe.json()["detail"]
    assert "access_token" not in visiteur.cookies


def test_le_defi_de_connexion_ne_nomme_aucune_passkey(moteur):
    _appareil_enregistre(moteur)
    options = _defi_de_connexion(_visiteur())
    assert not options.get("allowCredentials"), (
        "Le défi public liste des passkeys : il dit de quelqu'un qu'il a un compte."
    )
    assert options["userVerification"] == "required"


# ── Retirer ───────────────────────────────────────────────────────────────────


def test_retirer_ferme_les_autres_sessions_et_garde_celle_qui_retire(moteur):
    appareil, _, email = _appareil_enregistre(moteur)
    ici = _connecter(email)
    ailleurs = _visiteur()
    ailleurs.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(ailleurs))},
    )
    assert ailleurs.get("/auth/me").status_code == 200
    passkey = ici.get("/auth/passkeys").json()[0]

    assert ici.delete(f"/auth/passkeys/{passkey['id']}").status_code == 204

    assert ici.get("/auth/passkeys").json() == []
    assert ailleurs.get("/auth/me").status_code == 401, (
        "La session ouverte avec la passkey retirée lui survit."
    )
    visiteur = _visiteur()
    r = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(visiteur))},
    )
    assert r.status_code == 401


def test_la_passkey_d_un_autre_ne_se_distingue_pas_d_une_passkey_absente(moteur):
    _appareil_enregistre(moteur)
    _, autre = _compte(moteur)
    with Session(moteur) as s:
        passkey_id = s.exec(select(Passkey.id)).one()
    http = _connecter(autre)
    assert http.get("/auth/passkeys").json() == []
    assert http.delete(f"/auth/passkeys/{passkey_id}").status_code == 404
    assert http.delete("/auth/passkeys/999999").status_code == 404
    with Session(moteur) as s:
        assert s.exec(select(Passkey)).one()


# ── Le domaine ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "adresse, attendu",
    [
        ("https://residence.example", ("residence.example", "https://residence.example")),
        ("https://residence.example/", ("residence.example", "https://residence.example")),
        ("http://localhost:5173", ("localhost", "http://localhost:5173")),
        ("http://192.168.1.50", None),  # l'ORIGIN d'un nœud en standby
        ("https://serveur-interne", None),
        ("", None),
    ],
)
def test_le_domaine_est_l_hote_de_la_copropriete_servie(monkeypatch, adresse, attendu):
    from dataclasses import replace

    servie = replace(contexte.de_la_configuration(), adresse=adresse)
    monkeypatch.setattr(contexte, "courante", lambda: servie)
    if attendu is None:
        with pytest.raises(HTTPException) as refus:
            passkeys.domaine()
        assert refus.value.status_code == 409
    else:
        assert passkeys.domaine() == attendu


# ── La source : une seule porte avant d'ouvrir une session ────────────────────


def test_qui_ouvre_une_session_sur_une_preuve_juge_d_abord_le_compte():
    """Toute fonction de `app/` qui appelle `ouvrir_session` appelle `exiger_compte_ouvert`
    — sauf le renouvellement, qui prolonge une session déjà ouverte. Avant #3775, la
    règle (compte validé, adresse vérifiée) vivait dans `login` seul : une seconde façon
    d'entrer l'aurait oubliée sans un mot."""
    renouvellements = {("routers/auth.py", "refresh")}
    fautives, vues = [], set()
    for module in modules_app():
        for fonction in ast.walk(module.arbre):
            if not isinstance(fonction, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            appels = {
                n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", "")
                for n in ast.walk(fonction)
                if isinstance(n, ast.Call)
            }
            if "ouvrir_session" not in appels:
                continue
            cle = (module.rel, fonction.name)
            vues.add(cle)
            if cle not in renouvellements and "exiger_compte_ouvert" not in appels:
                fautives.append(cle)
    assert not fautives, f"ouvrent une session sans juger le compte : {fautives}"
    assert renouvellements <= vues, "un renouvellement déclaré n'ouvre plus de session"
    assert len(vues) >= 3, f"le relevé ne voit plus les appelants de `ouvrir_session` : {vues}"
