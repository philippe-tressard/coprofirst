"""Admin et Opérateur ne restent jamais vacants, quel que soit le geste.

La règle valait au retrait du rôle ; fermer ou supprimer le compte de son dernier titulaire a le
même effet, et se refuse de même (`utils/gestes_roles.exiger_fermeture_permise`). Un titulaire qui
n'est pas le dernier, un compte ordinaire ou déjà fermé : rien ne change. La fermeture après un
départ les épargne déjà (`depart_compte/regles.rattaches`, `test_depart_compte.py`).
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, Utilisateur
from app.models.roles import ROLE_OPERATEUR
from app.models.validations import DemandeSuppressionCompte
from tests.aides_base import compte, poser
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

OPERATEUR = f"admin,{ROLE_OPERATEUR}"
REFUS = "Il ne resterait plus aucun compte"


def _operateur(moteur, **champs) -> int:
    with Session(moteur) as s:
        return compte(s, prefixe="operateur", roles_json=OPERATEUR, **champs).id


def _actif(moteur, ident: int) -> bool | None:
    """`None` : le compte n'existe plus."""
    with Session(moteur) as s:
        lu = s.get(Utilisateur, ident)
        return lu.actif if lu else None


def _fermer(http, ident: int):
    return http.patch(f"/admin/utilisateurs/{ident}", json={"actif": False})


def _supprimer(http, ident: int):
    return http.delete(f"/admin/utilisateurs/{ident}")


@pytest.mark.parametrize("geste", [_fermer, _supprimer])
def test_le_dernier_operateur_ne_se_ferme_ni_ne_se_supprime(moteur, geste):
    admin, _ = client_http(moteur, RoleUtilisateur.admin, roles_json="admin")
    ident = _operateur(moteur)
    r = geste(admin, ident)
    assert r.status_code == 400 and r.json()["detail"].startswith(REFUS), r.text
    assert _actif(moteur, ident) is True

    _operateur(moteur)
    assert geste(admin, ident).status_code in (200, 204)
    assert not _actif(moteur, ident)


def test_le_dernier_administrateur_ne_se_ferme_pas_lui_meme(moteur):
    admin, moi = client_http(moteur, RoleUtilisateur.admin, roles_json="admin")
    r = _fermer(admin, moi)
    assert r.status_code == 400 and r.json()["detail"].startswith(REFUS), r.text
    assert _actif(moteur, moi) is True


def test_un_compte_deja_ferme_se_supprime(moteur):
    admin, _ = client_http(moteur, RoleUtilisateur.admin, roles_json="admin")
    ident = _operateur(moteur, actif=False)
    assert _supprimer(admin, ident).status_code in (200, 204)
    assert _actif(moteur, ident) is None


def test_la_demande_de_suppression_du_dernier_operateur_attend(moteur):
    admin, _ = client_http(moteur, RoleUtilisateur.admin, roles_json="admin")
    ident = _operateur(moteur)
    (demande,) = poser(moteur, DemandeSuppressionCompte(utilisateur_id=ident))
    r = admin.post(f"/admin/demandes-suppression/{demande}/traiter")
    assert r.status_code == 400 and r.json()["detail"].startswith(REFUS), r.text
    assert _actif(moteur, ident) is True
