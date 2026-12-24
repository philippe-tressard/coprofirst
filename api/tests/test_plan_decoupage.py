"""Le plan des lots : découper un étage d'après les tantièmes (#3932).

Les étages sont inventés (spec, règle 1). Le calcul se juge à ce qui en sort : des zones d'un seul
tenant, qui ne se chevauchent pas, ne sortent pas du contour, et dont les surfaces suivent les
poids donnés.
"""

from __future__ import annotations

import itertools

import pytest

from app.utils.plan import aires, geo
from app.utils.plan.bandes import trapezes
from app.utils.plan.decoupage import Demande, Etage, PlaceInsuffisante
from tests.aides_plan_niveaux import rect

ETAGE = [rect(0, 0, 24, 12)]
#: Il n'atteint aucune façade : les lots du bout le contournent.
COULOIR = rect(4, 5.25, 20, 6.75)


def _decouper(contours, couloir, obstacles, *rangees):
    """Les surfaces de chaque lot, par rangée, après vérification du dessin."""
    decoupe = Etage(contours, couloir, obstacles).decouper(
        tuple([p if isinstance(p, Demande) else Demande(p) for p in r] for r in rangees)
    )
    assert [len(c) for c in decoupe] == [len(r) for r in rangees]
    zones = [f for cote in decoupe for formes in cote for f in formes]
    for zone in zones:
        dehors = abs(geo.aire(zone)) - aires.aire_commune([zone], contours)
        assert dehors < 0.05, zone
        for obstacle in [*obstacles, *([couloir] if couloir else [])]:
            assert aires.aire_commune([zone], [obstacle]) < 0.05, (zone, obstacle)
    for a, b in itertools.combinations(zones, 2):
        assert aires.aire_commune([a], [b]) < 0.05, (a, b)
    return [[sum(abs(geo.aire(f)) for f in formes) for formes in cote] for cote in decoupe], decoupe


def _ecart_max(surfaces, poids):
    s, p = sum(map(sum, surfaces)), sum(map(sum, poids))
    return max(abs(a / s / (b / p) - 1) for x, y in zip(surfaces, poids) for a, b in zip(x, y))


def test_un_etage_courant_suit_les_tantiemes():
    poids = [[120, 80, 100], [90, 140, 60]]
    surfaces, decoupe = _decouper(ETAGE, COULOIR, [], *poids)
    assert _ecart_max(surfaces, poids) < 0.03
    #  Tout l'étage est distribué, sauf le couloir.
    assert sum(map(sum, surfaces)) == pytest.approx(24 * 12 - 16 * 1.5, abs=0.5)
    #  L'ordre donné est celui du dessin, de gauche à droite.
    gauches = [[min(x for f in formes for x, _ in f) for formes in cote] for cote in decoupe]
    assert all(cote == sorted(cote) for cote in gauches)


def test_un_couloir_debout_se_decoupe_de_haut_en_bas():
    debout = [[(y, x) for x, y in c] for c in ETAGE]
    poids = [[120, 80, 100], [90, 140, 60]]
    surfaces, decoupe = _decouper(debout, [(y, x) for x, y in COULOIR], [], *poids)
    assert _ecart_max(surfaces, poids) < 0.03
    hauts = [min(y for f in formes for _, y in f) for formes in decoupe[0]]
    assert hauts == sorted(hauts)


def test_deux_rangees_inegales_se_reglent_aux_bouts_du_couloir():
    """La limite entre les rangées passe plus bas : les lots du bout prennent l'angle."""
    poids = [[110, 90, 110], [75, 80, 75]]
    surfaces, _ = _decouper(ETAGE, COULOIR, [], *poids)
    assert _ecart_max(surfaces, poids) < 0.03
    assert sum(surfaces[0]) > sum(surfaces[1]) * 1.2


def test_un_contour_en_l_et_un_mur_de_biais():
    en_l = [[(0, 0), (30, 0), (30, 12), (14, 12), (14, 20), (0, 20)]]
    poids = [[100, 100, 100], [200, 80, 80]]
    surfaces, _ = _decouper(en_l, rect(3, 5, 27, 6.5), [], *poids)
    #  La rangée du haut voudrait davantage : la limite s'arrête à mi-chemin de la façade.
    assert _ecart_max(surfaces, poids) < 0.08
    biais = [[(0, 0), (24, 3), (24, 12), (0, 12)]]
    surfaces, _ = _decouper(biais, rect(3, 6, 21, 7.5), [], [70, 50], [60, 60])
    assert _ecart_max(surfaces, [[70, 50], [60, 60]]) < 0.05


def test_aucun_lot_n_enjambe_une_cage():
    """La cage va du couloir à la façade : une coupe se pose sur elle, quitte à s'écarter."""
    cage = rect(10, 0, 13, 5.25)
    _, decoupe = _decouper(ETAGE, COULOIR, [cage], [100, 100, 60], [100, 100])
    for formes in decoupe[0]:
        assert len(formes) == 1
        xs = [x for x, _ in formes[0]]
        assert max(xs) <= 10 or min(xs) >= 13


def test_une_cage_contre_le_couloir_creuse_la_zone_sans_la_couper():
    ascenseur = rect(11, 3.25, 13, 5.25)
    surfaces, decoupe = _decouper(ETAGE, COULOIR, [ascenseur], [100, 100, 100], [100, 100])
    assert all(len(formes) == 1 for formes in decoupe[0])
    assert _ecart_max(surfaces, [[100] * 3, [100] * 2]) < 0.03


def test_un_obstacle_au_milieu_d_un_lot_ne_laisse_pas_de_trou():
    """Une zone est un polygone simple : un lot qui entoure une gaine en a deux."""
    gaine = rect(5.5, 2, 6.5, 3)
    surfaces, decoupe = _decouper(ETAGE, COULOIR, [gaine], [100], [100])
    assert len(decoupe[0][0]) == 2
    assert sum(map(sum, surfaces)) == pytest.approx(24 * 12 - 16 * 1.5 - 1, abs=0.5)


def test_sans_couloir_et_d_un_seul_cote():
    surfaces, _ = _decouper(ETAGE, None, [], [100, 50], [100, 50])
    assert _ecart_max(surfaces, [[100, 50], [100, 50]]) < 0.03
    #  Une coursive : tous les lots du même côté, ils prennent tout.
    surfaces, _ = _decouper(ETAGE, None, [], [], [100, 50, 50])
    assert sum(surfaces[1]) == pytest.approx(24 * 12, abs=0.1)
    surfaces, _ = _decouper(ETAGE, rect(0, 10.5, 24, 12), [], [100, 50, 50], [])
    assert _ecart_max(surfaces, [[100, 50, 50], []]) < 0.03


def test_un_balcon_deja_dessine_diminue_ce_que_le_logement_attend():
    surfaces, _ = _decouper(ETAGE, None, [], [Demande(100, dehors=20), Demande(100)], [])
    dedans, plein = surfaces[0]
    assert dedans + 20 == pytest.approx(plein, rel=0.02)


def test_une_rangee_sans_place_le_dit():
    #  Le couloir longe la façade : il n'y a rien au-dessous.
    with pytest.raises(PlaceInsuffisante):
        _decouper(ETAGE, rect(0, 10.5, 24, 12), [], [100], [100])
    with pytest.raises(PlaceInsuffisante):
        _decouper([rect(0, 0, 3, 2)], None, [], [1] * 30, [])


def test_les_bandes_couvrent_ce_qui_reste():
    """L'aire des trapèzes est celle du contour, moins ce qui le creuse."""
    biais = [(0, 0), (20, 4), (20, 12), (0, 12)]
    trou = [(5, 5), (9, 6), (8, 9)]
    reste = sum(t.aire for t in trapezes([biais], [trou]))
    assert reste == pytest.approx(abs(geo.aire(biais)) - abs(geo.aire(trou)))
    a_cheval = rect(15, 0, 25, 6)
    commune = aires.aire_commune([biais], [a_cheval])
    assert sum(t.aire for t in trapezes([biais], [a_cheval])) == pytest.approx(
        abs(geo.aire(biais)) - commune
    )
