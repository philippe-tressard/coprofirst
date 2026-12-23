"""Le plan des lots, étape 2 : dessiner les niveaux, les lire, les contrôler (#3931).

La scène est inventée (spec, règle 1) : un bâtiment de 20 × 10 m tourné de 30° dans le repère de
la résidence, un second à côté, et des lots de numéros quelconques.
"""

from __future__ import annotations

import json
import math

import pytest
from sqlmodel import Session, select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Copropriete, Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur
from app.models.perimetre import Perimetre
from app.models.plan import PlanBatiment, PlanNiveau, PlanRepere, PlanZone, PlanZoneLot
from app.utils import horloge
from app.utils.perimetres import libelles
from app.utils.perimetres.arbre import _lire as arbre_lu
from app.utils.plan import aires, geo, niveaux
from app.utils.plan.lecture import enregistrer
from app.utils.plan.sources import Situation
from tests.aides_http import base_http, client_http


def _rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def _tourne(points, angle, dx=0.0, dy=0.0):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [(round(dx + x * c - y * s, 2), round(dy + x * s + y * c, 2)) for x, y in points]


# ── La géométrie ─────────────────────────────────────────────────────────────


def test_l_aire_commune_est_exacte_quelle_que_soit_la_forme():
    carre = _rect(0, 0, 10, 10)
    assert aires.aire_commune([carre], [_rect(5, 5, 15, 15)]) == pytest.approx(25)
    assert aires.aire_commune([carre], [_rect(10, 0, 20, 10)]) == 0
    #  Un « L » : le coin creux n'est pas partagé.
    ell = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]
    assert aires.aire_commune([ell], [_rect(4, 4, 10, 10)]) == pytest.approx(0)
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
    deux = [_rect(0, 0, 6, 10), _rect(4, 0, 10, 10)]
    assert aires.aire_commune(deux, [_rect(0, 0, 10, 10)]) == pytest.approx(100)


def test_le_repere_d_un_niveau_se_defait_au_centimetre():
    origine, angle = (12.34, -56.7), 27.3
    points = _rect(-8, 3, 15, 21)
    revenus = aires.vers_residence(aires.vers_niveau(points, origine, angle), origine, angle)
    for (x, y), (x2, y2) in zip(points, revenus):
        assert (x, y) == pytest.approx((x2, y2), abs=0.011)


def test_l_axe_suit_les_murs_et_reste_dans_le_sens_du_plan():
    murs = [_tourne(_rect(0, 0, 20, 10), 30)]
    assert aires.axe_des_murs(murs, 0.0) == pytest.approx(30, abs=0.2)
    assert aires.axe_des_murs(murs, 100.0) == pytest.approx(120, abs=0.2)
    assert aires.axe_des_murs(murs, -70.0) == pytest.approx(-60, abs=0.2)
    #  Dans cet axe, le bâtiment est droit.
    droit = aires.vers_niveau(murs[0], (0, 0), aires.axe_des_murs(murs, 0.0))
    assert abs(droit[0][1] - droit[1][1]) < 0.1


def test_le_libelle_d_un_l_tombe_dedans():
    ell = [(0, 0), (20, 0), (20, 3), (3, 3), (3, 20), (0, 20)]
    assert geo.dedans(aires.point_interieur(ell), ell)


def test_une_porte_suit_son_mur():
    assert aires.seuil_de_porte((5, 0), _rect(0, 0, 10, 10), 1.0) == [(4.5, 0), (5.5, 0)]
    a, b = aires.seuil_de_porte((10, 5), _rect(0, 0, 10, 10), 1.0)
    assert a[0] == b[0] == 10


# ── L'atelier ────────────────────────────────────────────────────────────────


@pytest.fixture
def scene(monkeypatch):
    """(base, admin, conseil, copropriétaire, identifiants) — un bâtiment tourné et ses lots."""
    with base_http(cles_etrangeres=True) as base:
        yield from _scene(base, monkeypatch)


def _scene(base, monkeypatch):
    with Session(base) as s:
        copro = Copropriete(nom="Résidence d'essai", adresse="1 rue Inventée")
        s.add(copro)
        s.flush()
        bat1, bat2 = (Batiment(numero=n, copropriete_id=copro.id) for n in "12")
        haut = Perimetre(code="essai:asc1", libelle="Ascenseur 1", desserte="circulation")
        bas = Perimetre(code="essai:asc2", libelle="Ascenseur 2", desserte="circulation")
        s.add_all([bat1, bat2, haut, bas])
        s.flush()
        s.add(PlanRepere(longitude=1.5, latitude=46.5, angle=0.0, lu_le=horloge.maintenant()))
        s.add(
            PlanBatiment(
                batiment_id=bat1.id,
                reference="B1",
                contour=json.dumps(_tourne(_rect(-10, -5, 10, 5), 30, 100, 50)),
            )
        )
        s.add(
            PlanBatiment(
                batiment_id=bat2.id,
                reference="B2",
                contour=json.dumps(_tourne(_rect(15, -5, 35, 5), 30, 100, 50)),
            )
        )

        def lot(numero, etage, nature=NatureLot.logement, bat=bat1, **k):
            objet = Lot(
                batiment_id=bat.id if bat else None,
                numero=numero,
                etage=etage,
                nature=nature,
                type=TypeLot.parking if nature == NatureLot.parking else TypeLot.appartement,
                **k,
            )
            s.add(objet)
            s.flush()
            return objet.id

        ids = {
            "bat1": bat1.id,
            "bat2": bat2.id,
            "asc1": haut.id,
            "asc2": bas.id,
            "l1": lot("901", 1, numero_usage="1"),
            "l2": lot("902", 1, numero_usage="2"),
            "l3": lot("903", 2),
            "p1": lot("951", -1, NatureLot.parking, None, circulation_perimetre_id=haut.id),
            "p2": lot("952", -1, NatureLot.parking, None, circulation_perimetre_id=bas.id),
        }
        s.commit()
        noeuds = arbre_lu(s)
    #  L'arbre se lit d'ordinaire dans la base de l'application : ici, celui de la scène.
    for module in (niveaux, libelles):
        monkeypatch.setattr(module, "arbre", lambda: noeuds)
    clients = [
        client_http(base, role)[0]
        for role in (
            RoleUtilisateur.admin,
            RoleUtilisateur.conseil_syndical,
            RoleUtilisateur.propriétaire,
        )
    ]
    yield base, *clients, ids


def _creer(admin, **corps):
    r = admin.post("/plan/niveaux", json=corps)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _enregistrer(admin, niveau_id, zones, **corps):
    lu = admin.get(f"/plan/niveaux/{niveau_id}").json()
    r = admin.put(
        f"/plan/niveaux/{niveau_id}",
        json={"revision": lu["revision"], "contours": lu["contours"], "zones": zones, **corps},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _zone(nature, x1, y1, x2, y2, *lots, **k):
    return {"nature": nature, "points": _rect(x1, y1, x2, y2), "lot_ids": list(lots), **k}


def test_un_niveau_nait_au_contour_du_batiment_et_droit(scene):
    _, admin, _, _, ids = scene
    niveau = admin.get(f"/plan/niveaux/{_creer(admin, batiment_id=ids['bat1'], etage=1)}").json()
    (contour,) = niveau["contours"]
    xs, ys = sorted({round(p[0]) for p in contour}), sorted({round(p[1]) for p in contour})
    assert (xs, ys) == ([-10, 10], [-5, 5])
    assert niveau["libelle"] and niveau["batiment"].startswith("Bât. 1")
    assert niveau["zones"] == [] and niveau["revision"] == 1


def test_ce_que_l_editeur_envoie_est_ce_qu_il_relit(scene):
    """Enregistrer vingt fois sans rien changer ne déplace rien : le repère est celui du niveau."""
    _, admin, conseil, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    zones = [
        _zone("lot", -10, -5, -1, 5, ids["l1"], portes=[[-1, 0.33]]),
        _zone("balcon", -10, 5, -5, 6.5, ids["l1"]),
        _zone("couloir", -1, -5, 1, 5, ids["l2"]),
    ]
    premier = _enregistrer(admin, n, zones, orientations={"bas": " Rue "})
    for _ in range(20):
        relu = admin.get(f"/plan/niveaux/{n}").json()
        suivant = _enregistrer(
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


def test_le_plan_ne_dit_ni_personne_ni_tantieme(scene):
    _, admin, conseil, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    (zone,) = conseil.get(f"/plan/niveaux/{n}").json()["zones"]
    assert set(zone["lots"][0]) == {"id", "nom_du_lot", "numero", "nature"}


def test_un_editeur_depasse_est_refuse(scene):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {"revision": lu["revision"], "contours": lu["contours"], "zones": []}
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 200
    refus = admin.put(f"/plan/niveaux/{n}", json=corps)
    assert refus.status_code == 409 and "entre-temps" in refus.json()["detail"]


@pytest.mark.parametrize(
    "zone",
    [
        {"nature": "inconnue", "points": _rect(0, 0, 1, 1)},
        {"nature": "lot", "points": [(0, 0), (1, 1)]},
        {"nature": "lot", "points": [(0, 0), (1, 1), (2, 2)]},
        {"nature": "lot", "points": _rect(0, 0, 5_000, 1)},
    ],
)
def test_une_forme_impossible_est_refusee(scene, zone):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {"revision": 1, "contours": lu["contours"], "zones": [zone]}
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 422


def test_un_lot_inconnu_ne_defait_pas_le_dessin(scene):
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    lu = admin.get(f"/plan/niveaux/{n}").json()
    corps = {
        "revision": lu["revision"],
        "contours": lu["contours"],
        "zones": [_zone("lot", 0, 0, 1, 1, 999_999)],
    }
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 400
    corps["zones"] = [_zone("cage", 0, 0, 1, 1, circulation_perimetre_id=999_999)]
    assert admin.put(f"/plan/niveaux/{n}", json=corps).status_code == 400
    assert admin.get(f"/plan/niveaux/{n}").json() == lu


def test_copier_reprend_le_dessin_sans_les_lots(scene):
    _, admin, _, _, ids = scene
    n1 = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(
        admin,
        n1,
        [_zone("lot", -10, -5, 0, 5, ids["l1"], portes=[[0, 0]]), _zone("hall", 0, -5, 3, 5)],
        orientations={"haut": "Parc"},
    )
    n2 = _creer(admin, batiment_id=ids["bat1"], etage=2, copier_de=n1)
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
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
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
    n1 = _creer(admin, batiment_id=ids["bat1"], etage=1)
    n2 = _creer(admin, batiment_id=ids["bat1"], etage=2)
    voisin = _creer(admin, batiment_id=ids["bat2"], etage=1)
    commun = _creer(admin, batiment_id=None, etage=-1)
    with Session(base) as s:
        #  Le sous-sol commun est centré ailleurs : son repère n'est pas celui des étages.
        assert s.get(PlanNiveau, commun).origine_x != s.get(PlanNiveau, n1).origine_x
    lu = _enregistrer(
        admin, n1, [_zone("cage", -9, -4, -6, 1, circulation_perimetre_id=ids["asc1"])]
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
    n3 = _creer(admin, batiment_id=ids["bat1"], etage=3)
    assert len(admin.get(f"/plan/niveaux/{n3}").json()["zones"]) == 1
    lu = _enregistrer(
        admin, n1, [_zone("cage", -5, -4, -2, 1, colonne=1, circulation_perimetre_id=ids["asc1"])]
    )
    admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter")
    (posee,) = admin.get(f"/plan/niveaux/{n3}").json()["zones"]
    assert posee["points"] == [[-5, -4], [-2, -4], [-2, 1], [-5, 1]]


def test_seule_une_cage_se_reporte(scene):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    lu = _enregistrer(admin, n, [_zone("couloir", 0, 0, 2, 2)])
    assert admin.post(f"/plan/zones/{lu['zones'][0]['id']}/reporter").status_code == 400


def test_resituer_la_residence_ne_deplace_aucun_niveau(scene):
    """L'origine suit les parcelles choisies : en cocher une de plus la décale."""
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    lu = _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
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


# ── Les contrôles ────────────────────────────────────────────────────────────


def _alertes(admin, code):
    r = admin.get("/plan/controles")
    assert r.status_code == 200, r.text
    return [a for a in r.json()["alertes"] if a["code"] == code]


def test_rien_a_controler_tant_que_rien_n_est_dessine(scene):
    _, admin, *_ = scene
    assert admin.get("/plan/controles").json() == {
        "alertes": [],
        "lots_places": 0,
        "lots_total": 5,
    }


def test_les_lots_non_places_se_disent_par_etage(scene):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    objets = {a["lieu"]: a["objets"] for a in _alertes(admin, "lots_non_places")}
    assert ["Logement 902"] in objets.values() and ["Logement 903"] in objets.values()
    assert objets["SS 1"] == ["Place 951", "Place 952"]


def _parts(base, valeurs, code="generale", denominateur=1000):
    with Session(base) as s:
        cle = CleDeCharges(code=code, libelle=code, denominateur=denominateur)
        s.add(cle)
        s.flush()
        for lot_id, n in valeurs.items():
            s.add(QuotePartLot(lot_id=lot_id, cle_id=cle.id, numerateur=n))
        s.commit()


def test_l_ecart_aux_tantiemes_compte_le_balcon_a_moitie_et_pas_la_terrasse(scene):
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    zones = [_zone("lot", -10, -5, 0, 5, ids["l1"]), _zone("lot", 0, -5, 10, 5, ids["l2"])]
    _enregistrer(admin, n, zones)
    #  Sans clé, rien n'est mesuré : cela se dit.
    assert len(_alertes(admin, "tantiemes_non_mesures")) == 1

    #  Une clé qui ne couvre qu'un des deux lots ne sert pas de mesure.
    _parts(base, {ids["l1"]: 1}, "partielle")
    assert len(_alertes(admin, "tantiemes_non_mesures")) == 1

    _parts(base, {ids["l1"]: 110, ids["l2"]: 100, ids["l3"]: 90})
    assert _alertes(admin, "tantiemes_non_mesures") == []
    assert _alertes(admin, "ecart_tantiemes") == []

    #  Une terrasse de 100 m² n'y change rien ; un balcon de 100 m² compte pour 50.
    _enregistrer(admin, n, zones + [_zone("terrasse", 0, 5, 10, 15, ids["l2"])])
    assert _alertes(admin, "ecart_tantiemes") == []
    _enregistrer(admin, n, zones + [_zone("balcon", 0, 5, 10, 15, ids["l2"])])
    ecarts = {a["objets"][0]: a["mesure"] for a in _alertes(admin, "ecart_tantiemes")}
    #  100 et 150 m² pour 110 et 100 : −24 % et +26 %.
    assert ecarts == {"Logement 901": -24, "Logement 902": 26}


def test_deux_lots_reunis_se_comparent_ensemble_et_un_duplex_pas_du_tout(scene):
    base, admin, _, _, ids = scene
    _parts(base, {ids["l1"]: 10, ids["l2"]: 10, ids["l3"]: 400})
    n1 = _creer(admin, batiment_id=ids["bat1"], etage=1)
    n2 = _creer(admin, batiment_id=ids["bat1"], etage=2)
    _enregistrer(
        admin,
        n1,
        [_zone("lot", -10, -5, 0, 5, ids["l1"], ids["l2"]), _zone("lot", 0, -5, 10, 5, ids["l3"])],
    )
    (reunis, seul) = _alertes(admin, "ecart_tantiemes")
    assert reunis["objets"] == ["Logement 901 + Logement 902"]
    #  Le lot 903 dessiné aussi au-dessus : ses tantièmes valent pour deux étages.
    _enregistrer(admin, n2, [_zone("lot", 0, -5, 10, 5, ids["l3"])])
    assert _alertes(admin, "ecart_tantiemes") == []


def test_une_place_plus_proche_d_une_autre_circulation(scene):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=None, etage=-1)
    places = lambda a, b: [  # noqa: E731
        _zone("cage", -20, -2, -18, 2, circulation_perimetre_id=ids["asc1"]),
        _zone("cage", 18, -2, 20, 2, circulation_perimetre_id=ids["asc2"]),
        _zone("lot", -15, -2, -12, 3, a),
        _zone("lot", 12, -2, 15, 3, b),
    ]
    _enregistrer(admin, n, places(ids["p1"], ids["p2"]))
    assert _alertes(admin, "place_loin") == []
    _enregistrer(admin, n, places(ids["p2"], ids["p1"]))
    assert {a["objets"][0] for a in _alertes(admin, "place_loin")} == {"Place 951", "Place 952"}


def test_chevauchement_debord_et_colonne_decalee(scene):
    _, admin, _, _, ids = scene
    n1 = _creer(admin, batiment_id=ids["bat1"], etage=1)
    n2 = _creer(admin, batiment_id=ids["bat1"], etage=2)
    #  Des voisines qui se touchent, un balcon hors façade : rien à dire.
    propres = [
        _zone("lot", -9.9, -4.9, 0, 4.9, ids["l1"]),
        _zone("cage", 0, -4.9, 3, 4.9, colonne=7),
        _zone("balcon", -9.9, 4.9, -5, 6.5, ids["l1"]),
    ]
    _enregistrer(admin, n1, propres)
    for code in ("chevauchement", "hors_contour", "colonne_decalee"):
        assert _alertes(admin, code) == []

    _enregistrer(admin, n1, propres + [_zone("lot", 2, -4.9, 12, 4.9, ids["l2"])])
    (croise,) = _alertes(admin, "chevauchement")
    assert croise["objets"] == ["Cage", "Logement 902"] and croise["mesure"] == 9.8
    (dehors,) = _alertes(admin, "hors_contour")
    assert dehors["objets"] == ["Logement 902"] and dehors["niveau_id"] == n1

    _enregistrer(admin, n2, [_zone("cage", 5, -4.9, 8, 4.9, colonne=7)])
    (decalee,) = _alertes(admin, "colonne_decalee")
    assert decalee["niveau_id"] == n1


# ── Les droits, et ce qui tombe avec quoi ────────────────────────────────────


def test_le_conseil_lit_l_administration_dessine(scene):
    _, admin, conseil, resident, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    for chemin in ("/plan/niveaux", f"/plan/niveaux/{n}"):
        assert conseil.get(chemin).status_code == 200
        assert resident.get(chemin).status_code == 403
    for chemin in ("/plan/controles", f"/plan/niveaux/{n}/atelier"):
        assert conseil.get(chemin).status_code == 403
        assert admin.get(chemin).status_code == 200
    corps = {"revision": 1, "contours": [_rect(0, 0, 1, 1)], "zones": []}
    assert conseil.put(f"/plan/niveaux/{n}", json=corps).status_code == 403
    assert conseil.post("/plan/niveaux", json={"etage": -1}).status_code == 403
    assert conseil.delete(f"/plan/niveaux/{n}").status_code == 403


def test_l_atelier_propose_d_abord_les_lots_de_l_etage(scene):
    _, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    lu = admin.get(f"/plan/niveaux/{n}/atelier").json()
    assert [(x["id"], x["au_niveau"], x["place"]) for x in lu["lots"]] == [
        (ids["l2"], True, False),
        (ids["l1"], True, True),
        (ids["l3"], False, False),
    ]
    assert {c["id"] for c in lu["circulations"]} == {ids["asc1"], ids["asc2"]}
    assert len(lu["natures"]) == 9
    commun = _creer(admin, batiment_id=None, etage=-1)
    lots = admin.get(f"/plan/niveaux/{commun}/atelier").json()["lots"]
    assert {x["id"] for x in lots} == {ids["p1"], ids["p2"]}


def test_un_lot_change_de_batiment_reste_detachable(scene):
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    with Session(base) as s:
        s.get(Lot, ids["l1"]).batiment_id = ids["bat2"]
        s.commit()
    assert ids["l1"] in {x["id"] for x in admin.get(f"/plan/niveaux/{n}/atelier").json()["lots"]}


def test_supprimer_un_niveau_ne_touche_aucun_lot(scene):
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    assert admin.delete(f"/plan/niveaux/{n}").status_code == 204
    with Session(base) as s:
        assert s.exec(select(PlanZone)).all() == [] and s.exec(select(PlanZoneLot)).all() == []
        assert s.get(Lot, ids["l1"]) is not None


def test_supprimer_un_lot_laisse_sa_zone(scene):
    base, admin, _, _, ids = scene
    n = _creer(admin, batiment_id=ids["bat1"], etage=1)
    _enregistrer(admin, n, [_zone("lot", -10, -5, 0, 5, ids["l1"])])
    with Session(base) as s:
        s.delete(s.get(Lot, ids["l1"]))
        s.commit()
    (zone,) = admin.get(f"/plan/niveaux/{n}").json()["zones"]
    assert zone["lots"] == [] and zone["libelle"] == ""
