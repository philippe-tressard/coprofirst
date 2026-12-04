"""Un vrai jeton d'appareil, émis par son vrai parcours (#2770, #2771, #3182).

`test_jetons_appareil.py` balaie toutes les routes avec un jeton de chaque portée, et
`test_televisions.py` lit ce qu'une TV reçoit : les deux émettent par les routes de
l'application, jamais en écrivant la ligne à la main — un jeton fabriqué ne dirait
rien du parcours qui le délivre. Une exception : l'écran de hall, coupé (#3183), n'a plus de
parcours — son jeton d'AVANT la coupure s'écrit à la main (`jeton_d_ecran_d_avant`).
"""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_appareil import nouveau_brut
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.ecrans import Ecran
from app.utils import horloge
from tests.aides_http import client_http


def jeton_de_montre(moteur) -> str:
    """Le téléphone connecté relie une montre (`POST /montres`)."""
    telephone, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    r = telephone.post("/montres", json={"plateforme": "watchos"})
    assert r.status_code == 201, r.text
    return r.json()["jeton"]


def jeton_de_tv(moteur, personne: TestClient | None = None, nom: str = "Salon") -> str:
    """La TV demande un appairage, la personne le confirme DEPUIS SON PROFIL
    (`POST /televisions`), la TV échange son code. `personne` : un client connecté —
    à défaut, un résident, que rien ne distingue du conseil pour appairer sa TV."""
    tv = TestClient(app)
    demande = tv.post("/ecrans/appairage")
    assert demande.status_code == 200, demande.text
    if personne is None:
        personne, _ = client_http(moteur, RoleUtilisateur.résident)
    confirme = personne.post(
        "/televisions", json={"code_court": demande.json()["code_court"], "nom": nom}
    )
    assert confirme.status_code == 201, confirme.text
    r = tv.post("/ecrans/appairage/jeton", json={"code_appareil": demande.json()["code_appareil"]})
    assert r.status_code == 200, r.text
    assert r.json()["portee"] == "tv", r.json()
    return r.json()["jeton"]


def jeton_d_ecran_d_avant(moteur) -> str:
    """Un écran de hall appairé AVANT la coupure (#3183), son jeton encore dans les délais.
    Écrit à la main : l'appairage d'un écran n'existe plus (`POST /ecrans` → 410)."""
    brut = nouveau_brut()
    with Session(moteur) as s:
        s.add(
            Ecran(
                nom="Hall 2",
                perimetre="résidence",
                empreinte=empreinte(brut),
                expire_le=horloge.maintenant() + timedelta(days=20),
            )
        )
        s.commit()
    return brut
