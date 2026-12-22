"""Les passkeys présentées par les apps : quelles origines l'API admet (#3904).

L'app Android (Credential Manager) écrit dans sa réponse l'origine
`android:apk-key-hash:<empreinte du signataire>` ; l'app iOS, `https://<hôte>` comme le
navigateur. La liste est fermée (`app/auth/origines_apps`) : la clé actuelle de Google Play,
jamais celle de débogage du poste, jamais une origine `android:` reçue pour sa forme.
Les deux cérémonies (enregistrer, entrer) se jugent sur la même liste.

Les cérémonies de bout en bout, l'appareil logiciel et le reste des refus :
`test_passkeys.py`.
"""

from __future__ import annotations

from functools import partial

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import origines_apps, passkeys
from app.auth.jwt import hash_password
from app.main import app
from app.models.passkeys import Passkey
from tests.aides_base import compte
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_passkeys import Appareil, enregistrer
from tests.aides_passkeys import defi_de_connexion as _defi_de_connexion
from tests.aides_passkeys import origine as _origine

MOT_DE_PASSE = "Passkey-Apps-1"

#: Celle du certificat de débogage du poste (`assetlinks.json`, en dernier) : il ouvre
#: les liens dans les essais, il n'ouvre jamais une session.
EMPREINTE_DEBOGAGE = "DC:C2:DA:73:1A:A7:D7:FB:39:BA:36:67:DC:24:13:45:8D:B8:0F:78:C1:BA:CD:A8:90:86:9B:79:04:9E:1A:B1"

ORIGINE_PLAY = origines_apps.origine_android(origines_apps.EMPREINTE_SIGNATURE_PLAY)

#: Des origines qu'aucune app admise ne présente : la clé de débogage, une empreinte
#: inventée de la bonne forme, une chaîne `android:` quelconque, un autre site.
ORIGINES_REFUSEES = {
    "debogage": origines_apps.origine_android(EMPREINTE_DEBOGAGE),
    #  Clés de la Play Console qu'aucun appareil n'a présentées : refusées jusqu'au constat.
    "play-post-quantique": origines_apps.origine_android(origines_apps.EMPREINTES_GOOGLE_PLAY[1]),
    "play-precedente": origines_apps.origine_android(origines_apps.EMPREINTES_GOOGLE_PLAY[2]),
    "empreinte-inconnue": origines_apps.origine_android("AB:" * 31 + "AB"),
    "android-arbitraire": "android:apk-key-hash:n-importe-quoi",
    "prefixe-seul": origines_apps.PREFIXE_ANDROID,
    "autre-site": "https://hameconnage.example",
}

_enregistrer = partial(enregistrer, mot_de_passe=MOT_DE_PASSE)


def _compte(moteur) -> str:
    with Session(moteur) as s:
        return compte(
            s,
            prefixe="passkey-app",
            hashed_password=hash_password(MOT_DE_PASSE),
            email_verifie=True,
        ).email


def _visiteur() -> TestClient:
    return TestClient(app, base_url="https://testserver")


def _defi_d_enregistrement(moteur):
    http = connecter(_compte(moteur), mot_de_passe=MOT_DE_PASSE)
    options = http.post("/auth/passkeys/defi", json={"mot_de_passe": MOT_DE_PASSE})
    assert options.status_code == 200, options.text
    return http, options.json()


# ── La liste ──────────────────────────────────────────────────────────────────


def test_l_origine_android_est_le_sha256_du_signataire_en_base64url_sans_remplissage():
    """La forme que Credential Manager écrit (`android:apk-key-hash:`), épinglée sur la
    clé de Google Play : un encodage faux refuserait chaque passkey de l'app."""
    assert ORIGINE_PLAY == "android:apk-key-hash:b57Nn9UwzDsYrl5w2bZBkMJqfgkN8yiSU7S86JypWWw"


def test_une_empreinte_qui_n_est_pas_un_sha256_est_refusee():
    with pytest.raises(ValueError):
        origines_apps.origine_android("AB:CD")


def test_les_origines_admises_sont_le_site_et_la_cle_actuelle_de_google_play():
    admises = passkeys.origines_admises("https://residence.example")
    assert admises[0] == "https://residence.example"
    assert admises[1:] == [ORIGINE_PLAY]
    assert EMPREINTE_DEBOGAGE not in origines_apps.EMPREINTES_GOOGLE_PLAY
    assert not set(ORIGINES_REFUSEES.values()) & set(admises)


# ── Les cérémonies ────────────────────────────────────────────────────────────


def test_l_app_android_enregistre_une_passkey_puis_entre_avec(moteur):
    http, options = _defi_d_enregistrement(moteur)
    appareil = Appareil(ORIGINE_PLAY)
    r = http.post("/auth/passkeys", json={"nom": "app", "reponse": appareil.creer(options)})
    assert r.status_code == 201, r.text
    visiteur = _visiteur()
    entree = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(visiteur))},
    )
    assert entree.status_code == 200, entree.text
    assert "access_token" in visiteur.cookies


def _entrer_depuis(moteur, origine: str):
    """Une passkey créée dans le navigateur, présentée depuis `origine` → (visiteur, réponse)."""
    appareil = Appareil(_origine())
    _enregistrer(connecter(_compte(moteur), mot_de_passe=MOT_DE_PASSE), appareil)
    visiteur = _visiteur()
    r = visiteur.post(
        "/auth/passkeys/connexion",
        json={"reponse": appareil.presenter(_defi_de_connexion(visiteur), origine=origine)},
    )
    return visiteur, r


def test_une_passkey_du_site_entre_aussi_par_l_app_android(moteur):
    """La même passkey, créée dans le navigateur, se présente depuis l'app : c'est le
    sens de `get_login_creds` dans `assetlinks.json`."""
    _, r = _entrer_depuis(moteur, ORIGINE_PLAY)
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("origine", ORIGINES_REFUSEES.values(), ids=ORIGINES_REFUSEES.keys())
def test_une_autre_origine_n_enregistre_rien(moteur, origine):
    http, options = _defi_d_enregistrement(moteur)
    reponse = Appareil(origine).creer(options)
    assert http.post("/auth/passkeys", json={"nom": "x", "reponse": reponse}).status_code == 400
    with Session(moteur) as s:
        assert not s.exec(select(Passkey)).all()


@pytest.mark.parametrize("origine", ORIGINES_REFUSEES.values(), ids=ORIGINES_REFUSEES.keys())
def test_une_autre_origine_n_ouvre_aucune_session(moteur, origine):
    visiteur, r = _entrer_depuis(moteur, origine)
    assert r.status_code == 401
    assert r.json()["detail"] == passkeys.NON_RECONNUE
    assert "access_token" not in visiteur.cookies
