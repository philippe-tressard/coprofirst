"""Le plan des lots : les contrôles de cohérence, des alertes jamais des refus (#3931)."""

from __future__ import annotations

from sqlmodel import Session

from app.models.charges import CleDeCharges, QuotePartLot
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    un_lot_dessine,
    zone_saisie,
)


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
    un_lot_dessine(admin, ids)
    objets = {a["lieu"]: a["objets"] for a in _alertes(admin, "lots_non_places")}
    assert ["Logement 2 (lot\u00a0902)"] in objets.values() and [
        "Logement (lot\u00a0903)"
    ] in objets.values()
    assert objets["SS 1"] == ["Place (lot\u00a0951)", "Place (lot\u00a0952)"]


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
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    zones = [
        zone_saisie("lot", -10, -5, 0, 5, ids["l1"]),
        zone_saisie("lot", 0, -5, 10, 5, ids["l2"]),
    ]
    enregistrer_niveau(admin, n, zones)
    #  Sans clé, rien n'est mesuré : cela se dit.
    assert len(_alertes(admin, "tantiemes_non_mesures")) == 1

    #  Une clé qui ne couvre qu'un des deux lots ne sert pas de mesure.
    _parts(base, {ids["l1"]: 1}, "partielle")
    assert len(_alertes(admin, "tantiemes_non_mesures")) == 1

    _parts(base, {ids["l1"]: 110, ids["l2"]: 100, ids["l3"]: 90})
    assert _alertes(admin, "tantiemes_non_mesures") == []
    assert _alertes(admin, "ecart_tantiemes") == []

    #  Une terrasse de 100 m² n'y change rien ; un balcon de 100 m² compte pour 50.
    enregistrer_niveau(admin, n, zones + [zone_saisie("terrasse", 0, 5, 10, 15, ids["l2"])])
    assert _alertes(admin, "ecart_tantiemes") == []
    enregistrer_niveau(admin, n, zones + [zone_saisie("balcon", 0, 5, 10, 15, ids["l2"])])
    ecarts = {a["objets"][0]: a["mesure"] for a in _alertes(admin, "ecart_tantiemes")}
    #  100 et 150 m² pour 110 et 100 : −24 % et +26 %.
    assert ecarts == {"Logement 1 (lot\u00a0901)": -24, "Logement 2 (lot\u00a0902)": 26}


def test_deux_lots_reunis_se_comparent_ensemble_et_un_duplex_pas_du_tout(scene):
    base, admin, _, _, ids = scene
    _parts(base, {ids["l1"]: 10, ids["l2"]: 10, ids["l3"]: 400})
    n1 = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    n2 = creer_niveau(admin, batiment_id=ids["bat1"], etage=2)
    enregistrer_niveau(
        admin,
        n1,
        [
            zone_saisie("lot", -10, -5, 0, 5, ids["l1"], ids["l2"]),
            zone_saisie("lot", 0, -5, 10, 5, ids["l3"]),
        ],
    )
    (reunis, seul) = _alertes(admin, "ecart_tantiemes")
    assert reunis["objets"] == ["Logement 1 (lot\u00a0901) + Logement 2 (lot\u00a0902)"]
    #  Le lot 903 dessiné aussi au-dessus : ses tantièmes valent pour deux étages.
    enregistrer_niveau(admin, n2, [zone_saisie("lot", 0, -5, 10, 5, ids["l3"])])
    assert _alertes(admin, "ecart_tantiemes") == []


def test_une_place_plus_proche_d_une_autre_circulation(scene):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    places = lambda a, b: [  # noqa: E731
        zone_saisie("cage", -20, -2, -18, 2, circulation_perimetre_id=ids["asc1"]),
        zone_saisie("cage", 18, -2, 20, 2, circulation_perimetre_id=ids["asc2"]),
        zone_saisie("lot", -15, -2, -12, 3, a),
        zone_saisie("lot", 12, -2, 15, 3, b),
    ]
    enregistrer_niveau(admin, n, places(ids["p1"], ids["p2"]))
    assert _alertes(admin, "place_loin") == []
    enregistrer_niveau(admin, n, places(ids["p2"], ids["p1"]))
    assert {a["objets"][0] for a in _alertes(admin, "place_loin")} == {
        "Place (lot\u00a0951)",
        "Place (lot\u00a0952)",
    }


def test_chevauchement_debord_et_colonne_decalee(scene):
    _, admin, _, _, ids = scene
    n1 = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    n2 = creer_niveau(admin, batiment_id=ids["bat1"], etage=2)
    #  Des voisines qui se touchent, un balcon hors façade : rien à dire.
    propres = [
        zone_saisie("lot", -9.9, -4.9, 0, 4.9, ids["l1"]),
        zone_saisie("cage", 0, -4.9, 3, 4.9, colonne=7),
        zone_saisie("balcon", -9.9, 4.9, -5, 6.5, ids["l1"]),
    ]
    enregistrer_niveau(admin, n1, propres)
    for code in ("chevauchement", "hors_contour", "colonne_decalee"):
        assert _alertes(admin, code) == []

    enregistrer_niveau(admin, n1, propres + [zone_saisie("lot", 2, -4.9, 12, 4.9, ids["l2"])])
    (croise,) = _alertes(admin, "chevauchement")
    assert croise["objets"] == ["Cage", "Logement 2 (lot\u00a0902)"] and croise["mesure"] == 9.8
    (dehors,) = _alertes(admin, "hors_contour")
    assert dehors["objets"] == ["Logement 2 (lot\u00a0902)"] and dehors["niveau_id"] == n1

    enregistrer_niveau(admin, n2, [zone_saisie("cage", 5, -4.9, 8, 4.9, colonne=7)])
    (decalee,) = _alertes(admin, "colonne_decalee")
    assert decalee["niveau_id"] == n1
