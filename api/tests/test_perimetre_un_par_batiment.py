"""Un bâtiment a un seul périmètre actif, quel que soit le geste qui le lui donne (#4368).

Seule la duplication d'une branche le vérifiait. Deux nœuds actifs sur un bâtiment :
`perimetre_du_batiment` en retient un, et ce que l'autre porte ne vise plus ses résidents.
"""

import pytest
from sqlmodel import Session, select

from app.models.core import RoleUtilisateur
from app.models.perimetre import Perimetre
from app.seed.patrimoine import poser_arborescence
from app.utils import perimetres as P
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.conftest import poser_quatre_batiments

PRIS = "a déjà son périmètre"


@pytest.fixture()
def arbre(moteur):
    """L'arbre semé sur quatre bâtiments : le client d'un administrateur, et {code: id}."""
    with Session(moteur) as s:
        batiments = poser_quatre_batiments(s)
        poser_arborescence(s)
        s.commit()
        noeuds = {p.code: p.id for p in s.exec(select(Perimetre)).all()}
    P.invalider_cache()
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    yield admin, batiments, noeuds
    P.invalider_cache()


def _refuse(reponse) -> None:
    assert reponse.status_code == 422, reponse.text
    assert PRIS in reponse.json()["detail"]


def test_creer_un_second_perimetre_est_refuse(arbre):
    admin, (b1, *_), _ = arbre
    corps = {"code": "bat:bis", "libelle": "Bâtiment 1 bis", "batiment_id": b1}
    _refuse(admin.post("/perimetres", json=corps))
    assert admin.post("/perimetres", json=corps | {"batiment_id": None}).status_code == 201


def test_prendre_le_batiment_d_un_autre_est_refuse(arbre):
    admin, (b1, b2, *_), noeuds = arbre
    adresse = f"/perimetres/{noeuds[f'bat:{b2}']}"
    _refuse(admin.patch(adresse, json={"batiment_id": b1}))
    #  Garder le sien, ou se renommer, reste permis.
    assert admin.patch(adresse, json={"batiment_id": b2, "libelle": "B"}).status_code == 200


def test_reactiver_un_noeud_dont_le_batiment_est_repris_est_refuse(arbre):
    admin, (b1, *_), noeuds = arbre
    ancien = f"/perimetres/{noeuds[f'bat:{b1}']}"
    assert admin.patch(ancien, json={"actif": False}).status_code == 200
    corps = {"code": "bat:bis", "libelle": "Bâtiment 1 bis", "batiment_id": b1}
    assert admin.post("/perimetres", json=corps).status_code == 201
    _refuse(admin.patch(ancien, json={"actif": True}))
    #  Désactivé, il peut encore se corriger, et revenir sans son bâtiment.
    assert admin.patch(ancien, json={"libelle": "Ancien"}).status_code == 200
    assert admin.patch(ancien, json={"actif": True, "batiment_id": None}).status_code == 200


def test_un_double_deja_en_base_se_renomme_encore(arbre, moteur):
    """La garde juge le geste, pas l'état : un double d'avant elle se répare à l'écran."""
    admin, (b1, b2, *_), noeuds = arbre
    with Session(moteur) as s:
        double = s.get(Perimetre, noeuds[f"bat:{b2}"])
        double.batiment_id = b1
        s.add(double)
        s.commit()
    adresse = f"/perimetres/{noeuds[f'bat:{b2}']}"
    assert admin.patch(adresse, json={"libelle": "Double"}).status_code == 200
    assert admin.patch(adresse, json={"batiment_id": b2}).status_code == 200
