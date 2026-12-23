"""Le plan des lots, étape 1 : situer la résidence par les données ouvertes (#3930).

La géométrie est pure et se juge seule ; les services de l'IGN sont SIMULÉS (`_lire`
remplacé) sur une scène inventée, décrite en mètres puis convertie en degrés autour d'un
point quelconque. Aucune géométrie réelle n'entre dans le dépôt (spec, règle 1).

Scène : l'adresse tombe sur la chaussée, à 3 m au sud de la parcelle A (40 × 30 m), qui
porte deux bâtiments ; un voisin la touche sans y être ; une petite parcelle C, de l'autre
côté de la rue, est plus proche du point mais plus petite ; une parcelle B est trop loin.
"""

from __future__ import annotations

import asyncio
import math

import pytest
from sqlmodel import Session, select

from app.models.reglages import ConfigSite
from app.models.copropriete import Batiment, Copropriete
from app.models.core import RoleUtilisateur
from app.models.plan import PlanBatiment
from app.routers import plan as routeur
from app.utils.plan import geo, sources
from app.utils.plan.lecture import candidats_a_l_ecran
from tests.aides_http import base_http, client_http

ORIGINE = (1.5, 46.5)
K = math.pi / 180 * geo.RAYON_TERRE


def _deg(points):
    """Mètres (est, nord) autour d'`ORIGINE` → (lon, lat), fermé, à la GeoJSON."""
    lon0, lat0 = ORIGINE
    pts = [[lon0 + x / (K * math.cos(math.radians(lat0))), lat0 + y / K] for x, y in points]
    return pts + [pts[0]]


def _rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def _objet(points, **proprietes):
    return {
        "geometry": {"type": "MultiPolygon", "coordinates": [[_deg(points)]]},
        "properties": proprietes,
    }


ADRESSE = (0.0, -3.0)
PARCELLES = [
    _objet(
        _rect(-20, 0, 20, 30), idu="00001000AA0001", section="AA", numero="0001", contenance=1200
    ),
    _objet(_rect(25, 0, 33, 10), idu="00001000AA0002", section="AA", numero="0002", contenance=80),
    _objet(_rect(-5, -14, 5, -5), idu="00001000AB0003", section="AB", numero="0003", contenance=90),
]
BATIMENTS = [
    _objet(_rect(-15, 5, -5, 25), cleabs="BATIMENT_ESSAI_1"),
    _objet(_rect(5, 5, 15, 20), cleabs="BATIMENT_ESSAI_2"),
    #  Une annexe (un abri) : dans la parcelle, trop petite pour porter un numéro au dessin.
    _objet(_rect(15.5, 26, 19, 29), cleabs="ANNEXE_ESSAI"),
    #  Le voisin : deux sommets sur cinq dans la parcelle — il la touche, il n'en est pas.
    _objet([(19, 5), (35, 5), (35, 10), (27, 12), (19, 10)], cleabs="BATIMENT_VOISIN"),
]


async def _faux_lire(client, url, params):
    if url == sources.URL_GEOCODAGE:
        point = _deg([ADRESSE])[0]
        return {
            "features": [
                {
                    "geometry": {"type": "Point", "coordinates": point},
                    "properties": {"label": "1 rue Inventée 00001 Exempleville"},
                }
            ]
        }
    if url == sources.URL_PARCELLE:
        return {"features": PARCELLES}
    if url == sources.URL_WFS:
        assert params["CQL_FILTER"].startswith("INTERSECTS(geometrie,POLYGON((46.")
        return {"features": BATIMENTS}
    raise AssertionError(url)


@pytest.fixture
def ign(monkeypatch):
    monkeypatch.setattr(sources, "_lire", _faux_lire)
    monkeypatch.setattr(sources, "est_demo", lambda: False)


# ── La géométrie ─────────────────────────────────────────────────────────────


def test_le_filtre_du_wfs_ecrit_la_latitude_d_abord():
    """Constaté le 23/12/2026 : dans l'ordre (lon, lat), le filtre ne rendait rien."""
    assert geo.polygone_wfs([(2.0, 48.0), (2.1, 48.0), (2.1, 48.1)]).startswith(
        "POLYGON((48.00000000 2.00000000,48.00000000 2.10000000"
    )


def test_les_metres_tombent_juste():
    """Aller-retour mètres → degrés → mètres, au centimètre."""
    carre = _rect(-50, -40, 60, 70)
    revenus = geo.en_metres([tuple(p) for p in _deg(carre)][:-1], ORIGINE)
    assert revenus == [(float(x), float(y)) for x, y in carre]


def test_l_ecran_tourne_sans_mettre_en_miroir():
    """À l'angle 0, le nord est en haut ; tourner garde les distances et le sens de parcours."""
    est, nord = geo.a_l_ecran([(10.0, 0.0), (0.0, 10.0)], 0.0)
    assert est == pytest.approx((10.0, 0.0)) and nord == pytest.approx((0.0, -10.0))
    forme = _rect(0, 0, 20, 10)
    for angle in (0.0, 33.0, 90.0, -120.0):
        tournee = geo.a_l_ecran(forme, angle)
        assert abs(geo.aire(tournee)) == pytest.approx(200.0)
        assert geo.aire(tournee) == pytest.approx(-geo.aire(forme)), angle
    rue = geo.a_l_ecran([(0.0, 0.0), (math.cos(0.5), math.sin(0.5))], math.degrees(0.5))
    assert rue[1][1] == pytest.approx(rue[0][1])  # la rue est horizontale


def test_l_angle_de_la_rue_suit_le_cote_le_plus_proche():
    parcelle = [(0.0, 0.0), (10.0, 10.0), (0.0, 20.0), (-10.0, 10.0)]
    assert geo.angle_de_la_rue([parcelle], (6.0, 4.0)) == 45.0
    assert geo.angle_de_la_rue([parcelle], (-6.0, 4.0)) == -45.0
    assert geo.normaliser_angle(270) == -90.0 and geo.normaliser_angle(-450) == -90.0


def test_une_reponse_hors_forme_ne_rend_rien():
    for brut in (
        None,
        "x",
        {"type": "Point", "coordinates": [1, 2]},
        {"type": "Polygon"},
        {"type": "Polygon", "coordinates": [[["a", 1], [2, "b"]]]},
    ):
        assert geo.anneau_exterieur(brut) == []


# ── Les sources, simulées ────────────────────────────────────────────────────


def test_la_plus_grande_parcelle_proche_est_proposee(ign):
    trouves = asyncio.run(sources.candidats("1 rue Inventée"))
    assert [p.idu for p in trouves.parcelles][0] == "00001000AB0003"  # la plus proche…
    assert trouves.proposees() == ["00001000AA0001"]  # … n'est pas la plus probable
    ecran = candidats_a_l_ecran(trouves)
    assert [p.libelle for p in ecran.parcelles if p.proposee] == ["AA 0001"]


def test_seuls_les_batiments_de_la_parcelle_sont_gardes(ign):
    situation = asyncio.run(sources.situer("1 rue Inventée", ["00001000AA0001"]))
    assert [r for r, _ in situation.batiments] == [
        "BATIMENT_ESSAI_1",
        "BATIMENT_ESSAI_2",
        "ANNEXE_ESSAI",
    ]
    assert [round(abs(geo.aire(c))) for _, c in situation.batiments] == [200, 150, 10]
    assert situation.angle == 0.0  # la rue longe le bas de la parcelle


def test_une_parcelle_qui_n_est_pas_autour_est_refusee(ign):
    with pytest.raises(sources.SituationImpossible) as exc:
        asyncio.run(sources.situer("1 rue Inventée", ["00001000ZZ9999"]))
    assert exc.value.raison == sources.SituationImpossible.PARCELLE_INCONNUE


def test_rien_ne_part_de_la_demo(monkeypatch):
    appels = []
    monkeypatch.setattr(sources, "_lire", lambda *a: appels.append(a))
    monkeypatch.setattr(sources, "est_demo", lambda: True)
    with pytest.raises(sources.SituationImpossible) as exc:
        asyncio.run(sources.candidats("1 rue Inventée"))
    assert exc.value.raison == sources.SituationImpossible.EN_DEMO and not appels


def test_chaque_raison_a_sa_phrase():
    raisons = {v for k, v in vars(sources.SituationImpossible).items() if k.isupper()}
    phrases = {routeur._refus(sources.SituationImpossible(r)).detail for r in raisons}
    assert len(phrases) == len(raisons) == 7


# ── Les routes ───────────────────────────────────────────────────────────────


def _residence(moteur, actif: bool):
    with Session(moteur) as s:
        if not s.exec(select(Copropriete)).first():
            s.add(Copropriete(nom="Résidence d'essai", adresse="1 rue Inventée 00001 Exempleville"))
        s.add(Batiment(copropriete_id=1, numero="1"))
        s.add(ConfigSite(cle="plan_cadastre_actif", valeur="1" if actif else "0"))
        s.commit()
        return s.exec(select(Batiment)).first().id


def test_situer_rattacher_tourner(ign):
    with base_http() as moteur:
        batiment_id = _residence(moteur, actif=True)
        admin, _ = client_http(moteur, RoleUtilisateur.admin)

        assert admin.get("/plan").json()["situe"] is False
        reponse = admin.post("/plan/parcelles")
        assert reponse.status_code == 200, reponse.text
        candidats = reponse.json()
        choisies = [p["idu"] for p in candidats["parcelles"] if p["proposee"]]
        plan = admin.post("/plan/situer", json={"parcelles": choisies}).json()
        assert plan["situe"] and len(plan["contours"]) == 3 and plan["angle"] == 0.0
        assert plan["source"].startswith("Sources : IGN")
        assert (plan["largeur"], plan["hauteur"]) == pytest.approx((44.0, 34.0))

        premier = plan["contours"][0]["id"]
        plan = admin.put(f"/plan/contours/{premier}", json={"batiment_id": batiment_id}).json()
        assert plan["contours"][0]["libelle"] == "Bât. 1"

        plan = admin.put("/plan/angle", json={"angle": 90}).json()
        assert (plan["largeur"], plan["hauteur"]) == pytest.approx((34.0, 44.0))

        #  Relire la source garde le rattachement du contour de même référence, et l'angle.
        plan = admin.post("/plan/situer", json={"parcelles": choisies}).json()
        assert [c["batiment_id"] for c in plan["contours"]] == [batiment_id, None, None]
        assert plan["angle"] == 90.0

        #  Tourner sans fin reste dans les bornes : l'angle servi est ramené.
        for _ in range(5):
            reponse = admin.put("/plan/angle", json={"angle": plan["angle"] + 90})
            assert reponse.status_code == 200, reponse.text
            plan = reponse.json()
            assert -180 < plan["angle"] <= 180
        with Session(moteur) as s:
            assert len(s.exec(select(PlanBatiment)).all()) == 3


def test_les_contours_se_rangent_du_plus_grand_au_plus_petit(ign):
    """Le rang et le numéro du dessin se calculent dans l'API : le site et les apps
    numérotent de même, et une annexe ne couvre pas les bâtiments de son numéro."""
    with base_http() as moteur:
        batiment_id = _residence(moteur, actif=True)
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        plan = admin.post("/plan/situer", json={"parcelles": ["00001000AA0001"]}).json()
        servis = [(c["reference"], c["rang"], c["notable"]) for c in plan["contours"]]
        assert servis == [
            ("BATIMENT_ESSAI_1", 1, True),
            ("BATIMENT_ESSAI_2", 2, True),
            ("ANNEXE_ESSAI", 3, False),
        ]
        annexe = plan["contours"][2]["id"]
        plan = admin.put(f"/plan/contours/{annexe}", json={"batiment_id": batiment_id}).json()
        assert plan["contours"][2]["notable"] is True  # rattachée, elle porte son libellé
        #  Le cadastre coupe parfois un bâtiment en deux (le corps, la bande des balcons) : son
        #  nom ne s'écrit qu'une fois, sur le plus grand morceau (#3979).
        grand = plan["contours"][0]["id"]
        plan = admin.put(f"/plan/contours/{grand}", json={"batiment_id": batiment_id}).json()
        assert [c["notable"] for c in plan["contours"]] == [True, True, False]
        assert plan["contours"][0]["libelle"] == plan["contours"][2]["libelle"] != ""


def test_service_coupe_rien_ne_part(ign, monkeypatch):
    appels = []

    async def _espion(*a):
        appels.append(a)
        return {}

    monkeypatch.setattr(sources, "_lire", _espion)
    with base_http() as moteur:
        _residence(moteur, actif=False)
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        reponse = admin.post("/plan/parcelles")
        assert reponse.status_code == 400 and "Admin › Services" in reponse.json()["detail"]
        assert not appels


def test_le_conseil_lit_l_administration_regle(ign):
    with base_http() as moteur:
        _residence(moteur, actif=True)
        for role, lire, regler in (
            (RoleUtilisateur.résident, 403, 403),
            (RoleUtilisateur.propriétaire, 403, 403),
            (RoleUtilisateur.conseil_syndical, 200, 403),
            (RoleUtilisateur.admin, 200, 404),
        ):
            http, _ = client_http(moteur, role)
            assert http.get("/plan").status_code == lire, role
            assert http.put("/plan/angle", json={"angle": 10}).status_code == regler, role
            if role is not RoleUtilisateur.admin:
                assert http.post("/plan/parcelles").status_code == 403, role
        anonyme, _ = client_http(moteur, None)
        assert anonyme.get("/plan").status_code == 401
