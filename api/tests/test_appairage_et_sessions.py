"""Un appairage de TV confirmé suit les sessions du compte, comme les TV elles-mêmes.

La personne a confirmé le code, la TV ne l'a pas encore échangé : poser un mot de passe retire
cet appairage. L'échange et la fermeture des sessions s'attendent l'un l'autre, dans les deux sens.
Le reste de la vie d'une TV : `test_televisions.py`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import appairage_ecran
from app.auth.jetons_rafraichissement import revoquer_sessions
from app.auth.jwt import hash_password
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.ecrans import Television
from app.utils import horloge
from tests.aides_base import compte
from tests.aides_concurrence import attend, au_moment_de_valider
from tests.aides_http import client_http, connecter
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

MOT_DE_PASSE = "Television-Essai-1"


def _connecte_par_mot_de_passe(moteur) -> tuple[TestClient, int]:
    """Un compte dont la session vient de la vraie connexion, et son identifiant."""
    with Session(moteur) as s:
        u = compte(s, prefixe="tv", hashed_password=hash_password(MOT_DE_PASSE), email_verifie=True)
        email, ident = u.email, u.id
    return connecter(email, MOT_DE_PASSE), ident


def _appairage_confirme(personne: TestClient) -> str:
    """Un appairage que la personne a confirmé, et que la TV n'a pas encore échangé."""
    demande = TestClient(app).post("/ecrans/appairage").json()
    r = personne.post("/televisions", json={"code_court": demande["code_court"], "nom": "Salon"})
    assert r.status_code == 201, r.text
    return demande["code_appareil"]


def _echange(code_appareil: str):
    return TestClient(app).post("/ecrans/appairage/jeton", json={"code_appareil": code_appareil})


def _televisions(moteur, ident: int) -> list[Television]:
    with Session(moteur) as s:
        return list(s.exec(select(Television).where(Television.utilisateur_id == ident)).all())


def test_un_mot_de_passe_pose_retire_les_appairages_confirmes_du_compte(moteur):
    """Par la vraie route ; l'appairage d'un autre compte et celui que personne n'a confirmé
    restent."""
    personne, ident = _connecte_par_mot_de_passe(moteur)
    voisin, id_voisin = client_http(moteur, RoleUtilisateur.résident)
    le_sien, celui_du_voisin = _appairage_confirme(personne), _appairage_confirme(voisin)
    libre = TestClient(app).post("/ecrans/appairage").json()["code_appareil"]

    r = personne.post(
        "/auth/change-password",
        json={"mot_de_passe_actuel": MOT_DE_PASSE, "nouveau_mot_de_passe": "Television-Essai-2"},
    )
    assert r.status_code == 204, r.text

    refus = _echange(le_sien)
    assert refus.status_code == 400 and refus.json()["detail"] == "inconnu", refus.text
    assert _televisions(moteur, ident) == []
    assert _echange(celui_du_voisin).status_code == 200
    assert len(_televisions(moteur, id_voisin)) == 1
    assert _echange(libre).json()["detail"] == "en_attente"


def test_un_echange_attend_la_fermeture_des_sessions_en_cours(moteur):
    """L'échange prend la ligne (`with_for_update`) : arrivé pendant la fermeture, il l'attend,
    puis ne trouve plus rien."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    code = _appairage_confirme(personne)

    def echange():
        with Session(moteur) as s:
            return appairage_ecran.echanger(s, code, horloge.maintenant())

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        revoquer_sessions(s, ident)
        attente = fil.submit(echange)
        attend(attente)
        s.commit()
        assert attente.result(timeout=10) == (None, None, appairage_ecran.INCONNU)
    assert _televisions(moteur, ident) == []


def test_la_fermeture_des_sessions_attend_un_echange_en_cours(moteur, monkeypatch):
    """L'ordre inverse : la TV qui naît pendant la fermeture tombe avec les autres."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    code = _appairage_confirme(personne)

    def ferme():
        with Session(moteur) as s:
            revoquer_sessions(s, ident)
            s.commit()

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        au_moment_de_valider(monkeypatch, s, fil, ferme)
        monkeypatch.setattr(s, "refresh", lambda _: None)
        appairage_ecran.echanger(s, code, horloge.maintenant())
    assert _televisions(moteur, ident) == []


def test_deux_echanges_du_meme_code_ne_donnent_qu_une_tv(moteur, monkeypatch):
    """Le second attend le premier, puis ne trouve plus la demande."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    code = _appairage_confirme(personne)
    seconds = []

    def second():
        with Session(moteur) as s:
            seconds.append(appairage_ecran.echanger(s, code, horloge.maintenant()))

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        au_moment_de_valider(monkeypatch, s, fil, second)
        appairage_ecran.echanger(s, code, horloge.maintenant())
    assert seconds == [(None, None, appairage_ecran.INCONNU)]
    assert len(_televisions(moteur, ident)) == 1
