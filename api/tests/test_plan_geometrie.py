"""Le plan des lots : la géométrie d'un niveau (#3931)."""

from __future__ import annotations

import json
import math
import pathlib

import pytest

from app.utils.plan import aires
from tests.aides_plan_niveaux import rect, tourne

#: Des formes inventées, et la place de leur nom : l'éditeur du site exécute les mêmes.
CAS_LIBELLES = json.loads(
    (pathlib.Path(__file__).parent / "donnees" / "plan_libelles.json").read_text(encoding="utf-8")
)["cas"]


def test_l_aire_commune_est_exacte_quelle_que_soit_la_forme():
    carre = rect(0, 0, 10, 10)
    assert aires.aire_commune([carre], [rect(5, 5, 15, 15)]) == pytest.approx(25)
    assert aires.aire_commune([carre], [rect(10, 0, 20, 10)]) == 0
    #  Un « L » : le coin creux n'est pas partagé.
    ell = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    assert aires.aire_commune([ell], [rect(4, 4, 10, 10)]) == pytest.approx(0)
    assert aires.aire_commune([ell], [carre]) == pytest.approx(64)
    #  Un losange inscrit dans le carré : la moitié de son aire, sans approximation.
    losange = [(5, 0), (10, 5), (5, 10), (0, 5)]
    assert aires.aire_commune([losange], [carre]) == pytest.approx(50)
    #  Deux obliques qui se croisent, sans sommet commun : l'octogone régulier se calcule.
    tourne = [
        (
            5 + 5 * math.sqrt(2) * math.cos(math.radians(a)),
            5 + 5 * math.sqrt(2) * math.sin(math.radians(a)),
        )
        for a in (0, 90, 180, 270)
    ]
    assert aires.aire_commune([tourne], [carre]) == pytest.approx(200 * (math.sqrt(2) - 1))


def test_une_reunion_d_anneaux_ne_compte_pas_deux_fois():
    deux = [rect(0, 0, 6, 10), rect(4, 0, 10, 10)]
    assert aires.aire_commune(deux, [rect(0, 0, 10, 10)]) == pytest.approx(100)


def test_le_repere_d_un_niveau_se_defait_au_centimetre():
    origine, angle = (12.34, -56.7), 27.3
    points = rect(-8, 3, 15, 21)
    revenus = aires.vers_residence(aires.vers_niveau(points, origine, angle), origine, angle)
    for (x, y), (x2, y2) in zip(points, revenus):
        assert (x, y) == pytest.approx((x2, y2), abs=0.011)


def test_l_axe_suit_les_murs_et_reste_dans_le_sens_du_plan():
    murs = [tourne(rect(0, 0, 20, 10), 30)]
    assert aires.axe_des_murs(murs, 0.0) == pytest.approx(30, abs=0.2)
    assert aires.axe_des_murs(murs, 100.0) == pytest.approx(120, abs=0.2)
    assert aires.axe_des_murs(murs, -70.0) == pytest.approx(-60, abs=0.2)
    #  Dans cet axe, le bâtiment est droit.
    droit = aires.vers_niveau(murs[0], (0, 0), aires.axe_des_murs(murs, 0.0))
    assert abs(droit[0][1] - droit[1][1]) < 0.1


@pytest.mark.parametrize("cas", CAS_LIBELLES, ids=lambda c: c["nom"])
def test_un_nom_se_pose_ou_il_tient(cas):
    """La table est aussi celle de l'éditeur (`npm run lint:plan-libelles`) : un nom ne change
    pas de place quand on enregistre (#3979)."""
    points = [(x, y) for x, y in cas["points"]]
    x, y = centre = aires.point_interieur(points, cas["texte"])
    assert centre == pytest.approx(cas["centre"], abs=0.02)
    #  Ce que vaut la taille : à elle, la boîte du nom tient dans la zone ; au-delà, elle en sort.
    taille = aires.taille_du_libelle(points, cas["texte"], centre)
    lettres = max(2, len(cas["texte"])) * 0.72 / 0.85
    demi = (lettres / 2, 1 / 1.2)
    if cas["debout"]:
        taille, demi = taille * 1.4, demi[::-1]

    def dehors(t: float) -> float:
        boite = rect(x - t * demi[0], y - t * demi[1], x + t * demi[0], y + t * demi[1])
        return 4 * t * t * demi[0] * demi[1] - aires.aire_commune([points], [boite])

    assert dehors(taille) == pytest.approx(0, abs=1e-6)
    assert dehors(taille * 1.1) > 1e-3


def test_une_porte_suit_son_mur():
    assert aires.seuil_de_porte((5, 0), rect(0, 0, 10, 10), 1.0) == [(4.5, 0), (5.5, 0)]
    a, b = aires.seuil_de_porte((10, 5), rect(0, 0, 10, 10), 1.0)
    assert a[0] == b[0] == 10
