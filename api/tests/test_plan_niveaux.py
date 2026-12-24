"""Le plan des lots, étape 2 : dessiner les niveaux et les lire (#3931).

La scène et ses gestes : `aides_plan_niveaux`.
"""

from __future__ import annotations

import json
import math

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.plan import PlanBatiment, PlanNiveau, PlanZone, PlanZoneLot
from app.utils.libelles_lot import nom_du_lot
from app.utils.plan import aires, geo
from app.utils.libelles_lot import nom_du_lot
from app.utils.plan.lecture import enregistrer
from app.utils.libelles_lot import nom_du_lot
from app.utils.plan.sources import Situation
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    rect,
    un_lot_dessine,
    zone_saisie,
)


def test_un_niveau_nait_au_contour_du_batiment_et_droit(scene):
    _, admin, _, _, ids = scene
    niveau = admin.get(
        f"/plan/niveaux/{creer_niveau(admin, batiment_id=ids['bat1'], etage=1)}"
    ).json()
    (contour,) = niveau["contours"]
    xs, ys = sorted({round(p[0]) for p in contour}), sorted({round(p[1]) for p in contour})
    assert (xs, ys) == ([-10, 10], [-5, 5])
    assert niveau["libelle"] and niveau["batiment"].startswith("Bât. 1")
    assert niveau["zones"] == [] and niveau["revision"] == 1


def test_ce_que_l_editeur_envoie_est_ce_qu_il_relit(scene):
    """Enregistrer vingt fois sans rien changer ne déplace rien : le repère est celui du niveau."""
    _, admin, conseil, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    zones = [
        zone_saisie("lot", -10, -5, -1, 5, ids["l1"], portes=[[-1, 0.33]]),
        zone_saisie("balcon", -10, 5, -5, 6.5, ids["l1"]),
        zone_saisie("couloir", -1, -5, 1, 5, ids["l2"]),
    ]
    premier = enregistrer_niveau(admin, n, zones, orientations={"bas": " Rue "})
    for _ in range(20):
        relu = admin.get(f"/plan/niveaux/{n}").json()
        suivant = enregistrer_niveau(
            admin,
            n,
            [
                {
                    **{c: z[c] for c in ("nature", "points", "portes")},
                    "lot_ids": [x["id"] for x in z["lots"]],
                }
                for z in relu["zones"]
            ],
            orientations=relu["orientations"],
        )
    assert [z["points"] for z in suivant["zones"]] == [z["points"] for z in premier["zones"]]
    assert suivant["contours"] == premier["contours"]

    servi = conseil.get(f"/plan/niveaux/{n}").json()
    lot, balcon, couloir = servi["zones"]
    assert (lot["libelle"], lot["teinte"]) == ("1", "logement")
    assert lot["seuils"] == [[[-1, -0.12], [-1, 0.78]]]
    assert balcon["libelle"] == "Balcon"
    #  Un lot posé sur une partie commune n'a pas d'objet : il n'est pas gardé.
    assert couloir["lots"] == [] and servi["lots"] == [ids["l1"]]
    assert servi["orientations"]["bas"] == "Rue"
    assert [e["teinte"] for e in servi["legende"]] == ["logement", "balcon", "commune"]
    assert servi["legende"][0]["libelle"] == "Logement"


def test_les_niveaux_se_rangent_du_plus_bas_au_plus_haut(scene):
    """Leurs pastilles se lisent de gauche à droite en montant, sous-sols compris (#3992)."""
    _, admin, conseil, _, ids = scene
    for etage in (2, -1, 0, 1):
        creer_niveau(admin, batiment_id=ids["bat1"], etage=etage)
    commun = creer_niveau(admin, batiment_id=None, etage=-2)
    servis = conseil.get("/plan/niveaux").json()
    assert [n["etage"] for n in servis] == [-1, 0, 1, 2, -2]
    assert servis[-1]["id"] == commun


def test_un_sous_sol_commun_se_cadre_sur_ce_qui_est_dessine(scene):
    """Un seul bâtiment dessiné, ouvert dans le cadre de tous, serait illisible (#3999)."""
    _, admin, conseil, _, ids = scene
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    vierge = admin.get(f"/plan/niveaux/{n}").json()
    places = [zone_saisie("lot", 0, 0, 3, 4, ids["p1"])]
    enregistrer_niveau(admin, n, places, contours=[rect(0, 0, 8, 4)])
    lu = conseil.get(f"/plan/niveaux/{n}").json()
    assert lu["cadre"] == [-1, -1, 10, 6]
    #  L'éditeur garde toute la résidence : on y dessine le bâtiment suivant.
    assert lu["cadre_atelier"] == vierge["cadre_atelier"] and vierge["cadre_atelier"][2] > 40


def test_une_place_avec_une_porte_est_un_box(scene):
    base, admin, conseil, _, ids = scene
    with Session(base) as s:
        places = [
            Lot(
                batiment_id=ids["bat1"],
                numero=numero,
                etage=-1,
                nature=NatureLot.parking,
                type=TypeLot.parking,
            )
            for numero in ("951", "952")
        ]
        s.add_all(places)
        s.commit()
        box, ouverte = (p.id for p in places)
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=-1)
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", -9, -4, -6, 1, box, portes=[(-7.5, 1)]),
            zone_saisie("lot", -6, -4, -3, 1, ouverte),
        ],
    )
    servi = conseil.get(f"/plan/niveaux/{n}").json()
    assert [z["teinte"] for z in servi["zones"]] == ["box", "parking"]
    assert {e["teinte"]: e["libelle"] for e in servi["legende"]} == {
        "box": "Box",
        "parking": "Parking",
    }
    #  Le nom suit le dessin, partout où le lot est nommé, sans rien saisir (#4019).
    noms = [z["lots"][0]["nom_du_lot"] for z in servi["zones"]]
    assert noms == ["Box (lot\u00a0951)", "Parking (lot\u00a0952)"]
    with Session(base) as s:
        assert [nom_du_lot(s.get(Lot, i)) for i in (box, ouverte)] == noms
        assert nom_du_lot(s.get(Lot, box), "en") == "Lock-up garage (unit\u00a0951)"
    enregistrer_niveau(admin, n, [zone_saisie("lot", -9, -4, -6, 1, box)])
    with Session(base) as s:
        assert nom_du_lot(s.get(Lot, box)) == "Parking (lot\u00a0951)"
    natures = admin.get(f"/plan/niveaux/{n}/atelier").json()["natures"]
    assert ("Escalier", "ESC") in {(x["libelle"], x["sur_le_dessin"]) for x in natures}


def test_le_plan_ne_dit_ni_personne_ni_tantieme(scene):
    _, admin, conseil, _, ids = scene
    n = un_lot_dessine(admin, ids)
    (zone,) = conseil.get(f"/plan/niveaux/{n}").json()["zones"]
    assert set(zone["lots"][0]) == {"id", "nom_du_lot", "numero", "nature"}


def test_un_editeur_depasse_est_refuse(scene):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {"revision": lu["revision"], "contours": lu["contours"], "zones": []}
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 200
    refus = admin.put(f"/plan/niveaux/{n}", json=corps)
    assert refus.status_code == 409 and "entre-temps" in refus.json()["detail"]


@pytest.mark.parametrize(
    "zone",
    [
        {"nature": "inconnue", "points": rect(0, 0, 1, 1)},
        {"nature": "lot", "points": [(0, 0), (1, 1)]},
        {"nature": "lot", "points": [(0, 0), (1, 1), (2, 2)]},
        {"nature": "lot", "points": rect(0, 0, 5_000, 1)},
    ],
)
def test_une_forme_impossible_est_refusee(scene, zone):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {"revision": 1, "contours": lu["contours"], "zones": [zone]}
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 422


def test_un_lot_inconnu_ne_defait_pas_le_dessin(scene):
    base, admin, _, _, ids = scene
    n = un_lot_dessine(admin, ids)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {
        "revision": lu["revision"],
        "contours": lu["contours"],
        "zones": [zone_saisie("lot", 0, 0, 1, 1, 999_999)],
    }
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 400
    corps["zones"] = [zone_saisie("cage", 0, 0, 1, 1, circulation_perimetre_id=999_999)]
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 400
    assert admin.get(f"/plan/niveaux/{n}").json() == lu


def test_copier_reprend_le_dessin_sans_les_lots(scene):
    _, admin, _, _, ids = scene
    n1 = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    enregistrer_niveau(
        admin,
        n1,
        [
            zone_saisie("lot", -10, -5, 0, 5, ids["l1"], portes=[[0, 0]]),
            zone_saisie("hall", 0, -5, 3, 5),
        ],
        orientations={"haut": "Parc"},
    )
    n2 = creer_niveau(admin, batiment_id=ids["bat1"], etage=2, copier_de=n1)
    copie = admin.get(f"/plan/niveaux/{n2}").json()
    modele = admin.get(f"/plan/niveaux/{n1}").json()
    assert [z["points"] for z in copie["zones"]] == [z["points"] for z in modele["zones"]]
    assert copie["zones"][0]["portes"] == [[0, 0]] and copie["lots"] == []
    assert copie["cadre"] == modele["cadre"] and copie["orientations"]["haut"] == "Parc"


@pytest.mark.parametrize(
    ("corps", "code"),
    [
        ({"batiment_id": None, "etage": 1}, 400),
        ({"batiment_id": 999_999, "etage": 1}, 404),
        ({"batiment_id": "bat1", "etage": 1}, 409),
        ({"batiment_id": "bat2", "etage": 1, "copier_de": "n"}, 400),
        ({"batiment_id": "bat1", "etage": 99}, 422),
    ],
)
def test_ce_qui_ne_se_cree_pas(scene, corps, code):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    valeurs = {**ids, "n": n}
    r = admin.post("/plan/niveaux", json={c: valeurs.get(v, v) for c, v in corps.items()})
    assert r.status_code == code, r.text


def test_un_batiment_sans_contour_le_dit(scene):
    base, admin, _, _, ids = scene
    with Session(base) as s:
        for ligne in s.exec(select(PlanBatiment)).all():
            ligne.batiment_id = None
            s.add(ligne)
        s.commit()
    r = admin.post("/plan/niveaux", json={"batiment_id": ids["bat1"], "etage": 1})
    assert r.status_code == 400 and "contour" in r.json()["detail"]


# ── Les colonnes ─────────────────────────────────────────────────────────────


def _au_sol(base, zone_id):
    with Session(base) as s:
        zone = s.get(PlanZone, zone_id)
        niveau = s.get(PlanNiveau, zone.niveau_id)
        return aires.vers_residence(
            json.loads(zone.contour), (niveau.origine_x, niveau.origine_y), niveau.angle
        )


def test_reporter_une_cage_la_superpose_jusqu_au_sous_sol_commun(scene):
    base, admin, _, _, ids = scene
    n1 = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    n2 = creer_niveau(admin, batiment_id=ids["bat1"], etage=2)
    voisin = creer_niveau(admin, batiment_id=ids["bat2"], etage=1)
    commun = creer_niveau(admin, batiment_id=None, etage=-1)
    with Session(base) as s:
        #  Le sous-sol commun est centré ailleurs : son repère n'est pas celui des étages.
        assert s.get(PlanNiveau, commun).origine_x != s.get(PlanNiveau, n1).origine_x
    lu = enregistrer_niveau(
        admin, n1, [zone_saisie("cage", -9, -4, -6, 1, circulation_perimetre_id=ids["asc1"])]
    )
    (cage,) = lu["zones"]
    r = admin.post(f"/plan/zones/{cage['id']}/reporter")
    assert r.status_code == 200, r.text
    assert r.json()["zones"][0]["colonne"] == 1

    for autre in (n2, commun):
        (posee,) = admin.get(f"/plan/niveaux/{autre}").json()["zones"]
        assert posee["colonne"] == 1 and posee["circulation_perimetre_id"] == ids["asc1"]
        for p, q in zip(_au_sol(base, cage["id"]), _au_sol(base, posee["id"])):
            assert p == pytest.approx(q, abs=0.02)
    assert admin.get(f"/plan/niveaux/{voisin}").json()["zones"] == []

    #  Un étage neuf la reçoit d'office ; la reporter à nouveau la déplace, sans la doubler.
    n3 = creer_niveau(admin, batiment_id=ids["bat1"], etage=3)
    assert len(admin.get(f"/plan/niveaux/{n3}").json()["zones"]) == 1
    lu = enregistrer_niveau(
        admin,
        n1,
        [zone_saisie("cage", -5, -4, -2, 1, colonne=1, circulation_perimetre_id=ids["asc1"])],
    )
    admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter")
    (posee,) = admin.get(f"/plan/niveaux/{n3}").json()["zones"]
    assert posee["points"] == [[-5, -4], [-2, -4], [-2, 1], [-5, 1]]


def test_l_escalier_et_l_ascenseur_se_distinguent(scene):
    """Le dessin porte l'abrégé, la légende le mot ; une « cage » d'avant se précise (#3990)."""
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    haut = creer_niveau(admin, batiment_id=ids["bat1"], etage=2)
    lu = enregistrer_niveau(admin, n, [zone_saisie("cage", -9, -4, -6, 1)])
    admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter")
    codes = [x["code"] for x in admin.get(f"/plan/niveaux/{n}/atelier").json()["natures"]]
    assert {"cage", "escalier", "ascenseur"} <= set(codes)

    zones = [
        zone_saisie("escalier", -9, -4, -6, 1, colonne=1, circulation_perimetre_id=ids["asc1"]),
        zone_saisie("ascenseur", -5, -4, -3, 1, colonne=2),
    ]
    lu = enregistrer_niveau(admin, n, zones)
    assert [(z["libelle"], z["colonne"]) for z in lu["zones"]] == [("ESC", 1), ("ASC", 2)]
    assert [x["libelle"] for x in lu["legende"]] == ["ESC : escalier", "ASC : ascenseur"]
    codes = [x["code"] for x in admin.get(f"/plan/niveaux/{n}/atelier").json()["natures"]]
    assert "cage" not in codes

    #  Reporter l'escalier précise la cage déjà posée au-dessus.
    assert admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter").status_code == 200
    assert [z["nature"] for z in admin.get(f"/plan/niveaux/{haut}").json()["zones"]] == ["escalier"]


def test_la_porte_du_hall_sur_la_facade_est_l_entree_a_tous_les_etages(scene):
    _, admin, _, _, ids = scene
    rdc = creer_niveau(admin, batiment_id=ids["bat1"], etage=0)
    haut = creer_niveau(admin, batiment_id=ids["bat1"], etage=2)
    voisin = creer_niveau(admin, batiment_id=ids["bat2"], etage=0)
    contour = [[-10, -5], [10, -5], [10, 5], [-10, 5]]
    #  Deux portes : celle du bas donne dehors, celle du haut sur le couloir.
    hall = zone_saisie("hall", -1, 0, 1, 5, portes=[[0, 5], [0, 0]])
    lu = enregistrer_niveau(admin, rdc, [hall], contours=[contour])
    (ici,) = lu["entrees"]
    assert (ici["depuis"], ici["vers"]) == ([0, 6.8], [0, 5])
    assert (ici["libelle"], ici["a_ce_niveau"]) == ("Entrée résidence", True)
    #  La flèche tient dans le cadre.
    assert lu["cadre"][1] + lu["cadre"][3] >= 6.8

    (vue,) = admin.get(f"/plan/niveaux/{haut}").json()["entrees"]
    assert (vue["depuis"], vue["vers"]) == ([0, 6.8], [0, 5])
    assert (vue["libelle"], vue["a_ce_niveau"]) == ("Entrée résidence (RDC)", False)
    assert admin.get(f"/plan/niveaux/{voisin}").json()["entrees"] == []


def test_seule_une_cage_se_reporte(scene):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    lu = enregistrer_niveau(admin, n, [zone_saisie("couloir", 0, 0, 2, 2)])
    assert admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter").status_code == 400


def test_resituer_la_residence_ne_deplace_aucun_niveau(scene):
    """L'origine suit les parcelles choisies : en cocher une de plus la décale."""
    base, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    lu = enregistrer_niveau(admin, n, [zone_saisie("lot", -10, -5, 0, 5, ids["l1"])])
    avant = _au_sol(base, lu["zones"][0]["id"])
    k = math.pi / 180 * geo.RAYON_TERRE
    #  La même scène, relue depuis une origine 10 m plus à l'est et 20 m plus au nord.
    with Session(base) as s:
        enregistrer(
            s,
            Situation(
                adresse_lue="",
                longitude=1.5 + 10 / (k * math.cos(math.radians(46.5))),
                latitude=46.5 + 20 / k,
                angle=0.0,
                parcelles=[],
                batiments=[],
            ),
        )
    for (x, y), (x2, y2) in zip(avant, _au_sol(base, lu["zones"][0]["id"])):
        assert (x2, y2) == pytest.approx((x - 10, y - 20), abs=0.02)


# ── Les droits, et ce qui tombe avec quoi ────────────────────────────────────


def test_le_conseil_lit_l_administration_dessine(scene):
    _, admin, conseil, resident, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    for chemin in ("/plan/niveaux", f"/plan/niveaux/{n}"):
        assert conseil.get(chemin).status_code == 200
        assert resident.get(chemin).status_code == 403
    for chemin in ("/plan/controles", f"/plan/niveaux/{n}/atelier"):
        assert conseil.get(chemin).status_code == 403
        assert admin.get(chemin).status_code == 200
    corps = {"revision": 1, "contours": [rect(0, 0, 1, 1)], "zones": []}
    assert conseil.put(f"/plan/niveaux/{n}", json=corps).status_code == 403
    assert conseil.post("/plan/niveaux", json={"etage": -1}).status_code == 403
    assert conseil.delete(f"/plan/niveaux/{n}").status_code == 403


def test_l_atelier_propose_d_abord_les_lots_de_l_etage(scene):
    _, admin, _, _, ids = scene
    n = un_lot_dessine(admin, ids)
    lu = admin.get(f"/plan/niveaux/{n}/atelier").json()
    assert [(x["id"], x["au_niveau"], x["place"]) for x in lu["lots"]] == [
        (ids["l2"], True, False),
        (ids["l1"], True, True),
        (ids["l3"], False, False),
    ]
    assert {c["id"] for c in lu["circulations"]} == {ids["asc1"], ids["asc2"]}
    assert len(lu["natures"]) == 10
    commun = creer_niveau(admin, batiment_id=None, etage=-1)
    lots = admin.get(f"/plan/niveaux/{commun}/atelier").json()["lots"]
    assert {x["id"] for x in lots} == {ids["p1"], ids["p2"]}


def test_un_lot_change_de_batiment_reste_detachable(scene):
    base, admin, _, _, ids = scene
    n = un_lot_dessine(admin, ids)
    with Session(base) as s:
        s.get(Lot, ids["l1"]).batiment_id = ids["bat2"]
        s.commit()
    assert ids["l1"] in {x["id"] for x in admin.get(f"/plan/niveaux/{n}/atelier").json()["lots"]}


def test_supprimer_un_niveau_ne_touche_aucun_lot(scene):
    base, admin, _, _, ids = scene
    n = un_lot_dessine(admin, ids)
    assert admin.delete(f"/plan/niveaux/{n}").status_code == 204
    with Session(base) as s:
        assert s.exec(select(PlanZone)).all() == [] and s.exec(select(PlanZoneLot)).all() == []
        assert s.get(Lot, ids["l1"]) is not None


def test_supprimer_un_lot_laisse_sa_zone(scene):
    base, admin, _, _, ids = scene
    n = un_lot_dessine(admin, ids)
    with Session(base) as s:
        s.delete(s.get(Lot, ids["l1"]))
        s.commit()
    (zone,) = admin.get(f"/plan/niveaux/{n}").json()["zones"]
    assert zone["lots"] == [] and zone["libelle"] == ""
