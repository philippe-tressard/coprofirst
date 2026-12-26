"""Le code remis à l'app : un usage, soixante secondes, un compte inchangé (#3905).

Chaque cas éprouve SA garde. « Mot de passe changé » en a deux : le geste emporte les codes
en attente (`revoquer_sessions`), et l'échange compare l'empreinte du compte — les deux se
vérifient à part, sans quoi l'une pourrait disparaître derrière l'autre.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.auth import remise_app
from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import fermer_apres_rejeu, revoquer_sessions
from app.auth.jwt import hash_password
from app.models.connexion_app import CodeConnexionApp
from app.models.core import Utilisateur
from app.models.jetons import RefreshToken
from app.models.passkeys import Passkey
from app.utils import horloge
from app.utils.suppression_compte import supprimer_compte
from tests.aides_connexion_app import (
    EXPIREE,
    MOT_DE_PASSE,
    DemandeDeLApp,
    client,
    codes,
    compte_a_passkey,
    echanger,
    modifier,
    obtenir_le_code,
)
from tests.aides_http import connecter
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`


def _refuse(r) -> None:
    assert (r.status_code, r.json()["detail"]) == (401, EXPIREE), r.text
    assert "set-cookie" not in r.headers


def _vieillir(moteur, secondes: int) -> None:
    """Recule l'échéance : le code a `secondes` de plus."""
    with Session(moteur) as s:
        for ligne in s.exec(select(CodeConnexionApp)).all():
            ligne.expire_le -= timedelta(seconds=secondes)
            s.add(ligne)
        s.commit()


def test_un_verificateur_faux_consomme_le_code(moteur):
    _, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    _refuse(echanger(client(), code, DemandeDeLApp().verificateur))
    _refuse(echanger(client(), code, demande.verificateur))


def test_un_code_presente_deux_fois_ferme_la_session_qu_il_a_ouverte(moteur, caplog):
    identifiant, appareil = compte_a_passkey(moteur)
    demande, telephone = DemandeDeLApp(), client()
    with Session(moteur) as s:
        email = s.get(Utilisateur, identifiant).email
    autre = connecter(email, MOT_DE_PASSE)
    code = obtenir_le_code(appareil, demande)
    assert echanger(telephone, code, demande.verificateur).status_code == 200
    assert telephone.get("/auth/me").status_code == 200, "le témoin"

    _refuse(echanger(client(), code, demande.verificateur))
    assert telephone.get("/auth/me").status_code == 401
    assert telephone.post("/auth/refresh").status_code == 401
    assert autre.get("/auth/me").status_code == 200, "les autres sessions restent"
    assert "code_app_rejoue" in caplog.text


def test_un_code_rejoue_ferme_aussi_la_session_renouvelee(moteur):
    _, appareil = compte_a_passkey(moteur)
    demande, telephone = DemandeDeLApp(), client()
    code = obtenir_le_code(appareil, demande)
    echanger(telephone, code, demande.verificateur)
    assert telephone.post("/auth/refresh").status_code == 200
    _refuse(echanger(client(), code, demande.verificateur))
    assert telephone.get("/auth/me").status_code == 401


def test_deux_echanges_simultanes_n_en_laissent_aucun(moteur):
    _, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    telephones = [client(), client()]
    with ThreadPoolExecutor(2) as fils:
        rendus = list(fils.map(lambda t: echanger(t, code, demande.verificateur), telephones))
    assert sorted(r.status_code for r in rendus) == [200, 401]
    assert [t.get("/auth/me").status_code for t in telephones] == [401, 401]


@pytest.mark.parametrize(("age", "attendu"), [(55, 200), (61, 401)])
def test_le_code_vaut_soixante_secondes(moteur, age, attendu):
    _, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    _vieillir(moteur, age)
    assert echanger(client(), code, demande.verificateur).status_code == attendu


def test_l_empreinte_du_compte_est_jugee_a_l_echange(moteur):
    """Le condensé change sans qu'aucun geste n'emporte le code : seule la comparaison tient."""
    identifiant, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    modifier(moteur, identifiant, hashed_password=hash_password("Un-Autre-Essai-2"))
    assert len(codes(moteur)) == 1, "le témoin : le code est toujours là"
    _refuse(echanger(client(), code, demande.verificateur))


@pytest.mark.parametrize("champ", ["actif", "email_verifie"])
def test_un_compte_ferme_entre_temps_est_refuse_et_le_code_consomme(moteur, champ):
    identifiant, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    modifier(moteur, identifiant, **{champ: False})
    assert echanger(client(), code, demande.verificateur).status_code == 403
    modifier(moteur, identifiant, **{champ: True})
    _refuse(echanger(client(), code, demande.verificateur))


@pytest.mark.parametrize("fermer", [revoquer_sessions, fermer_apres_rejeu])
def test_fermer_les_sessions_emporte_les_codes_en_attente(moteur, fermer):
    identifiant, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    with Session(moteur) as s:
        fermer(s, identifiant)
        s.commit()
    assert codes(moteur) == []
    _refuse(echanger(client(), code, demande.verificateur))


def test_retirer_la_passkey_emporte_le_code(moteur):
    identifiant, appareil = compte_a_passkey(moteur)
    with Session(moteur) as s:
        email = s.get(Utilisateur, identifiant).email
        passkey_id = s.exec(select(Passkey.id)).one()
    profil = connecter(email, MOT_DE_PASSE)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    assert profil.delete(f"/auth/passkeys/{passkey_id}").status_code == 204
    _refuse(echanger(client(), code, demande.verificateur))


def test_fermer_les_sessions_garde_les_codes_servis(moteur):
    """Un code servi doit encore dénoncer son rejeu : seuls ceux en attente partent."""
    identifiant, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    echanger(client(), code, demande.verificateur)
    with Session(moteur) as s:
        revoquer_sessions(s, identifiant)
        s.commit()
    assert [ligne.empreinte for ligne in codes(moteur)] == [empreinte(code)]


def test_un_tirage_emporte_les_codes_de_plus_de_dix_minutes(moteur):
    _, appareil = compte_a_passkey(moteur)
    vieux = obtenir_le_code(appareil, DemandeDeLApp())
    _vieillir(moteur, int(remise_app.GARDE.total_seconds()) - 5)
    recent = obtenir_le_code(appareil, DemandeDeLApp())
    assert {c.empreinte for c in codes(moteur)} == {empreinte(vieux), empreinte(recent)}
    _vieillir(moteur, 10)
    dernier = obtenir_le_code(appareil, DemandeDeLApp())
    assert {c.empreinte for c in codes(moteur)} == {empreinte(recent), empreinte(dernier)}


def test_le_code_part_avec_le_compte(moteur):
    identifiant, appareil = compte_a_passkey(moteur)
    obtenir_le_code(appareil, DemandeDeLApp())
    with Session(moteur) as s:
        supprimer_compte(s, identifiant)
        s.commit()
    assert codes(moteur) == []


def test_la_session_ouverte_porte_l_identifiant_tire_avec_le_code(moteur):
    identifiant, appareil = compte_a_passkey(moteur)
    demande = DemandeDeLApp()
    code = obtenir_le_code(appareil, demande)
    echanger(client(), code, demande.verificateur)
    (ligne,) = codes(moteur)
    assert ligne.servi_le is not None and ligne.servi_le <= horloge.maintenant()
    with Session(moteur) as s:
        assert s.exec(
            select(RefreshToken).where(
                RefreshToken.user_id == identifiant, RefreshToken.session_id == ligne.session_id
            )
        ).one()
