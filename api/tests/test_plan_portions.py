"""Un sous-sol commun se montre bâtiment par bâtiment autour d'un lot (#4019)."""

from __future__ import annotations

from importlib import import_module

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, TypeLien, UserLot
from app.models.perimetre import Perimetre
from app.utils.perimetres.arbre import _lire as arbre_lu
from app.utils.plan import portions
from tests.aides_http import client_http
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    rect,
    un_lot_dessine,
    zone_saisie,
)


@pytest.fixture(name="desservie")
def fixture_scene_desservie(scene, monkeypatch):
    """Les deux ascenseurs de la scène, rangés chacun sous le nœud de son bâtiment."""
    base, *_, ids = scene
    with Session(base) as s:
        for rang in "12":
            noeud = Perimetre(
                code=f"essai:bat{rang}", libelle=f"B{rang}", batiment_id=ids[f"bat{rang}"]
            )
            s.add(noeud)
            s.flush()
            s.get(Perimetre, ids[f"asc{rang}"]).parent_id = noeud.id
        s.commit()
        noeuds = arbre_lu(s)
    for module in (portions, import_module("app.utils.perimetres.arbre")):
        monkeypatch.setattr(module, "arbre", lambda: noeuds)
    return scene


def _sous_sol(admin, ids) -> int:
    """Le bâtiment 1 à droite et le 2 à gauche, à l'INVERSE des contours de l'IGN : la desserte
    décide. Un couloir court sous les deux ; la cave `l3` n'a pas de desserte."""
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    cage = {"colonne": 1, "circulation_perimetre_id": ids["asc1"]}
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", 10, 0, 13, 5, ids["p1"]),
            zone_saisie("ascenseur", 14, 0, 16, 2, **cage),
            zone_saisie("local_technique", 18, 0, 20, 5),
            zone_saisie("lot", -20, 0, -17, 5, ids["p2"]),
            zone_saisie("lot", -16, 0, -14, 2, ids["l3"]),
            zone_saisie("couloir", -20, 5, 20, 8),
        ],
        contours=[rect(-20, 0, 20, 8)],
    )
    return n


def test_un_lot_se_montre_sur_la_portion_du_batiment_qui_le_dessert(desservie):
    _, admin, conseil, _, ids = desservie
    niveau = conseil.get(f"/plan/niveaux/{_sous_sol(admin, ids)}").json()
    un, deux = niveau["portions"]
    assert (un["batiment_id"], un["lots"]) == (ids["bat1"], [ids["p1"]])
    assert un["batiment"] != deux["batiment"] and niveau["batiment"] == "Commun"
    #  Sa cage et le local voisin y sont, le couloir commun ne l'élargit pas.
    assert un["cadre"] == [9, -1, 12, 7]
    #  Un lot sans desserte suit le lot le plus proche.
    assert (deux["batiment_id"], deux["lots"]) == (ids["bat2"], sorted([ids["p2"], ids["l3"]]))
    assert deux["cadre"] == [-21, -1, 8, 7]


def test_sans_desserte_connue_le_niveau_se_montre_en_entier(scene):
    """Les ascenseurs de la scène ne sont à aucun bâtiment : rien à montrer de travers."""
    _, admin, conseil, _, ids = scene
    assert conseil.get(f"/plan/niveaux/{_sous_sol(admin, ids)}").json()["portions"] == []


def test_l_etage_d_un_batiment_n_a_pas_de_portion(scene):
    _, admin, conseil, _, ids = scene
    assert conseil.get(f"/plan/niveaux/{un_lot_dessine(admin, ids)}").json()["portions"] == []


def test_mes_lots_ne_recoit_que_ma_portion(desservie):
    """La portion d'un voisin dirait où est son lot (spec, règle 3)."""
    base, admin, _, _, ids = desservie
    _sous_sol(admin, ids)
    moi, ident = client_http(base, RoleUtilisateur.résident)
    with Session(base) as s:
        s.add(UserLot(user_id=ident, lot_id=ids["p2"], type_lien=TypeLien.propriétaire, actif=True))
        s.commit()
    (niveau,) = moi.get("/plan/mes-niveaux").json()
    (portion,) = niveau["portions"]
    assert (portion["batiment_id"], portion["lots"]) == (ids["bat2"], [ids["p2"]])
