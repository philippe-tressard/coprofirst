"""Le plan des lots : la proposition de découpage que reçoit l'éditeur (#3932).

Rien ne s'enregistre ; ce qui est remplacé est dit ; et une proposition enregistrée telle quelle ne
déclenche aucune alerte des contrôles : c'est la même règle des deux côtés."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.plan import PlanZone
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    poser_les_parts,
    rect,
    zone_saisie,
)

EN_L = [[-10, -5], [10, -5], [10, 5], [0, 5], [0, 11], [-10, 11]]
COULOIR = zone_saisie("couloir", -7, -0.7, 7, 0.7)
CAGE = zone_saisie("escalier", -1.5, 0.7, 1.5, 5, colonne=1)


@pytest.fixture(name="etage")
def _etage(scene):
    """(base, admin, niveau, lots) : un premier étage de six logements, avec un couloir."""
    base, admin, _, _, ids = scene
    with Session(base) as s:
        neufs = [
            Lot(
                batiment_id=ids["bat1"],
                numero=f"91{n}",
                numero_usage=str(n),
                etage=1,
                nature=NatureLot.logement,
                type=TypeLot.appartement,
            )
            for n in range(3, 7)
        ]
        s.add_all(neufs)
        s.commit()
        lots = [ids["l1"], ids["l2"], *(lot.id for lot in neufs)]
    return base, admin, creer_niveau(admin, batiment_id=ids["bat1"], etage=1), lots


def _proposer(admin, niveau, zones, contours=None, **corps):
    contours = contours or admin.get(f"/plan/niveaux/{niveau}").json()["contours"]
    r = admin.post(
        f"/plan/niveaux/{niveau}/decoupage", json={"contours": contours, "zones": zones, **corps}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _ordre(proposition):
    return [[lot["lot_ids"] for lot in cote] for cote in proposition["rangees"]]


@pytest.mark.parametrize(
    "contour, parts",
    [(None, [60, 45, 50, 30, 32, 65]), ([EN_L], [60, 45, 50, 55, 40, 70])],
    ids=["rectangle", "en_l"],
)
def test_une_proposition_enregistree_ne_declenche_aucune_alerte(etage, contour, parts):
    base, admin, niveau, lots = etage
    poser_les_parts(base, dict(zip(lots, parts)))
    fixes = [COULOIR, CAGE, zone_saisie("balcon", -10, -6, -5, -5, lots[0])]
    p = _proposer(admin, niveau, fixes, contour)
    assert p["horizontal"] and p["couloir"] and p["tantiemes"] and p["remplacees"] == []
    assert sorted(lot for z in p["zones"] for lot in z["lot_ids"]) == sorted(lots)
    enregistrer_niveau(
        admin, niveau, fixes + p["zones"], **({"contours": contour} if contour else {})
    )
    alertes = admin.get("/plan/controles").json()["alertes"]
    assert [a for a in alertes if a["niveau_id"] == niveau] == []


def test_un_etage_vide_se_lit_en_en_faisant_le_tour(etage):
    base, admin, niveau, lots = etage
    poser_les_parts(base, {lot: 50 for lot in lots})
    p = _proposer(admin, niveau, [COULOIR])
    assert _ordre(p) == [[[i] for i in lots[:3]], [[i] for i in lots[:2:-1]]]


def test_rien_n_est_enregistre(etage):
    base, admin, niveau, _ = etage
    avant = admin.get(f"/plan/niveaux/{niveau}").json()
    _proposer(admin, niveau, [COULOIR])
    assert admin.get(f"/plan/niveaux/{niveau}").json() == avant
    with Session(base) as s:
        assert s.exec(select(PlanZone)).all() == []


def test_l_ecart_annonce_est_celui_que_les_controles_diront(etage):
    """Une cage au milieu et trois lots du même côté : les tantièmes ne tombent pas juste."""
    base, admin, niveau, lots = etage
    poser_les_parts(base, dict(zip(lots, [50, 50, 50, 50, 50, 50])))
    p = _proposer(
        admin,
        niveau,
        [COULOIR, CAGE],
        rangees=[[[i] for i in lots[:3]], [[i] for i in lots[3:]]],
    )
    annonces = {lot["nom"]: lot["ecart"] for cote in p["rangees"] for lot in cote}
    enregistrer_niveau(admin, niveau, [COULOIR, CAGE] + p["zones"])
    alertes = admin.get("/plan/controles").json()["alertes"]
    lues = {a["objets"][0]: a["mesure"] for a in alertes if a["code"] == "ecart_tantiemes"}
    marques = {x["nom"] for cote in p["rangees"] for x in cote if x["a_verifier"]}
    assert marques == lues.keys()
    assert lues and lues == {nom: e for nom, e in annonces.items() if abs(e) > 15}


def test_un_etage_sans_tantiemes_se_partage_a_egalite_et_le_dit(etage):
    _, admin, niveau, lots = etage
    p = _proposer(admin, niveau, [COULOIR])
    assert p["tantiemes"] is False
    membres = [lot for cote in p["rangees"] for lot in cote]
    assert len(membres) == len(lots)
    #  Aucun écart annoncé : rien n'a été comparé.
    assert all(lot["ecart"] is None and lot["reserve"] is None for lot in membres)
    surfaces = [lot["surface"] for lot in membres]
    assert max(surfaces) / min(surfaces) < 1.1


def test_un_lot_sans_tantieme_recoit_une_surface_moyenne_et_est_nomme(etage):
    base, admin, niveau, lots = etage
    poser_les_parts(base, dict(zip(lots[:5], [40, 60, 50, 45, 55])))
    p = _proposer(admin, niveau, [COULOIR])
    assert p["tantiemes"] is True
    (orphelin,) = [x for cote in p["rangees"] for x in cote if x["reserve"] == "sans_tantiemes"]
    assert orphelin["lot_ids"] == [lots[5]] and orphelin["ecart"] is None
    surfaces = [x["surface"] for cote in p["rangees"] for x in cote]
    assert orphelin["surface"] == pytest.approx(sum(surfaces) / 6, rel=0.05)


def test_une_cle_qui_couvre_peu_de_lots_ne_dit_rien_de_l_etage(etage):
    base, admin, niveau, lots = etage
    poser_les_parts(base, {lots[0]: 900, lots[1]: 100}, "ascenseur")
    assert _proposer(admin, niveau, [COULOIR])["tantiemes"] is False


def test_un_duplex_ne_pese_que_sa_part_d_ici(etage):
    base, admin, niveau, lots = etage
    poser_les_parts(base, dict(zip(lots, [100, 50, 50, 50, 50, 50])))
    with Session(base) as s:
        batiment = s.get(Lot, lots[0]).batiment_id
    dessus = creer_niveau(admin, batiment_id=batiment, etage=2)
    enregistrer_niveau(admin, dessus, [zone_saisie("lot", -10, -5, 0, 5, lots[0])])
    p = _proposer(admin, niveau, [COULOIR])
    par_lot = {x["lot_ids"][0]: x for cote in p["rangees"] for x in cote}
    assert par_lot[lots[0]]["reserve"] == "autre_niveau" and par_lot[lots[0]]["ecart"] is None
    assert par_lot[lots[0]]["surface"] == pytest.approx(par_lot[lots[1]]["surface"], rel=0.05)


def test_ce_qui_est_remplace_est_dit_et_le_reste_est_garde(etage):
    base, admin, niveau, lots = etage
    zones = [
        COULOIR,
        #  Dessinés à l'envers de leurs numéros : cet ordre-là l'emporte.
        zone_saisie("lot", 0, -5, 10, -0.7, lots[0], lots[1]),
        zone_saisie("lot", -10, -5, 0, -0.7, lots[2]),
        zone_saisie("lot", -10, 0.7, 0, 5),
        zone_saisie("terrasse", 10, -5, 14, 5, lots[2]),
    ]
    p = _proposer(admin, niveau, zones)
    assert p["remplacees"] == [1, 2, 3]
    #  Deux lots réunis le restent ; ceux qui manquaient vont du côté le moins rempli.
    assert _ordre(p)[0][:2] == [[lots[2]], [lots[0], lots[1]]]
    assert sorted(x for cote in _ordre(p) for e in cote for x in e) == sorted(lots)

    #  Un lot retiré de la liste garde sa zone, que la proposition contourne.
    p = _proposer(admin, niveau, zones, rangees=[[[lots[0], lots[1]]], [[lots[3]], [lots[4]]]])
    assert p["remplacees"] == [1, 3]
    xs = [x for z in p["zones"] if lots[0] in z["lot_ids"] for x, _ in z["points"]]
    assert min(xs) >= 0


def test_sans_aucun_lot_rien_n_est_remplace(etage):
    _, admin, niveau, _ = etage
    p = _proposer(admin, niveau, [COULOIR, zone_saisie("lot", -10, -5, 0, -0.7)], rangees=[[], []])
    assert p["zones"] == [] and p["remplacees"] == [] and p["surface_libre"] > 100


def test_les_refus(scene, etage):
    _, admin, conseil, resident, ids = scene
    _, _, niveau, lots = etage
    corps = {"contours": [rect(-10, -5, 10, 5)], "zones": []}
    adresse = f"/plan/niveaux/{niveau}/decoupage"
    assert conseil.post(adresse, json=corps).status_code == 403
    assert resident.post(adresse, json=corps).status_code == 403
    assert admin.post("/plan/niveaux/9999/decoupage", json=corps).status_code == 404
    #  Un lot d'un autre bâtiment, un lot placé deux fois.
    r = admin.post(adresse, json={**corps, "rangees": [[[ids["p1"]]], []]})
    assert r.status_code == 400
    r = admin.post(adresse, json={**corps, "rangees": [[[lots[0]]], [[lots[0]]]]})
    assert r.status_code == 422
    #  Le couloir occupe tout le bas : il n'y a pas de place de ce côté.
    plein = {**corps, "zones": [zone_saisie("couloir", -10, 2, 10, 5)]}
    r = admin.post(adresse, json={**plein, "rangees": [[[lots[0]]], [[lots[1]]]]})
    assert r.status_code == 400 and "La place manque" in r.json()["detail"]
