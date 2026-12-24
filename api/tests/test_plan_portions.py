"""Un sous-sol commun se montre bâtiment par bâtiment autour d'un lot (#4019).

La scène (`aides_plan_niveaux`) : deux bâtiments de 20 × 10 m, à 5 m l'un de l'autre ; le niveau
commun se dessine dans leur axe, son origine au milieu des deux.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import RoleUtilisateur, TypeLien, UserLot
from tests.aides_http import client_http
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    rect,
    un_lot_dessine,
    zone_saisie,
)


def _sous_sol(admin, ids) -> int:
    """`p1` sous le bâtiment 1 ; `p2` sous la cour, devant le bâtiment 2."""
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", -20, -4, -17, 1, ids["p1"]),
            zone_saisie("lot", 10, 8, 13, 13, ids["p2"]),
        ],
        contours=[rect(-23, -6, 23, 14)],
    )
    return n


def test_chaque_lot_se_montre_au_droit_de_son_batiment(scene):
    _, admin, conseil, _, ids = scene
    niveau = conseil.get(f"/plan/niveaux/{_sous_sol(admin, ids)}").json()
    un, deux = niveau["portions"]
    assert (un["batiment_id"], un["lots"]) == (ids["bat1"], [ids["p1"]])
    assert (deux["batiment_id"], deux["lots"]) == (ids["bat2"], [ids["p2"]])
    assert un["batiment"] != deux["batiment"] and niveau["batiment"] == "Commun"
    #  Un bâtiment et sa marge, pas les deux ; la place sous la cour agrandit le sien.
    assert niveau["cadre"][2] > 45
    for portion in (un, deux):
        assert 21 <= portion["cadre"][2] <= 23
    assert deux["cadre"][3] > un["cadre"][3]


def test_l_etage_d_un_batiment_n_a_pas_de_portion(scene):
    _, admin, conseil, _, ids = scene
    assert conseil.get(f"/plan/niveaux/{un_lot_dessine(admin, ids)}").json()["portions"] == []


def test_mes_lots_ne_recoit_que_ma_portion(scene):
    """La portion d'un voisin dirait où est son lot (spec, règle 3)."""
    base, admin, _, _, ids = scene
    _sous_sol(admin, ids)
    moi, ident = client_http(base, RoleUtilisateur.résident)
    with Session(base) as s:
        s.add(UserLot(user_id=ident, lot_id=ids["p2"], type_lien=TypeLien.propriétaire, actif=True))
        s.commit()
    (niveau,) = moi.get("/plan/mes-niveaux").json()
    (portion,) = niveau["portions"]
    assert (portion["batiment_id"], portion["lots"]) == (ids["bat2"], [ids["p2"]])
