"""Un vrai jeton d'appareil, émis par son vrai parcours (#2770, #2771, #3182).

`test_jetons_appareil.py` balaie toutes les routes avec un jeton de chaque portée, et
`test_televisions.py` lit ce qu'une TV reçoit : les deux émettent par les routes de
l'application, jamais en écrivant la ligne à la main — un jeton fabriqué ne dirait
rien du parcours qui le délivre. Une exception : l'écran de hall, coupé (#3183), n'a plus de
parcours ni de modèle (#3271) — son jeton d'AVANT la coupure n'est plus connu de rien
(`jeton_d_ecran_d_avant`).
"""

from __future__ import annotations

import secrets

from fastapi.testclient import TestClient
from app.auth.jetons_appareil import nouveau_brut
from app.main import app
from app.models.core import RoleUtilisateur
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


def relier_un_telephone(telephone: TestClient) -> tuple[str, str]:
    """L'app connectée enregistre son téléphone (`POST /appareils`), puis demande son jeton
    de lecture (#4053). Rend l'abonnement et le jeton brut."""
    abonnement = secrets.token_urlsafe(24)
    corps = {"jeton": secrets.token_hex(32), "abonnement": abonnement}
    assert telephone.post("/appareils", json=corps).status_code == 204
    r = telephone.post(f"/appareils/{abonnement}/jeton-lecture")
    assert r.status_code == 201, r.text
    return abonnement, r.json()["jeton"]


def jeton_d_avertissement(moteur) -> str:
    """Le téléphone d'un résident, pour la bannière d'une alerte ⚡."""
    telephone, _ = client_http(moteur, RoleUtilisateur.résident)
    return relier_un_telephone(telephone)[1]


def jeton_d_ecran_d_avant() -> str:
    """Le jeton d'un écran de hall appairé AVANT la coupure (#3183), de la forme qu'émettait
    l'appairage. Son modèle a quitté le code (#3271), et la table `ecran` se retire au lot
    suivant : aucune table ne le connaît plus — l'app TV 1.3 qui le garde doit recevoir 401
    partout, comme avant."""
    return nouveau_brut()
