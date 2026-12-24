"""Le nom d'un local technique et les signes posés sur le plan des lots (#3999)."""

from __future__ import annotations

import pytest

from app.models.plan import NatureSigne
from app.utils.plan.signes import LIBELLES_SIGNE
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    zone_saisie,
)

EXTINCTEUR = {"nature": "extincteur", "point": [1.004, 2], "angle": 90}
SORTIE = {"nature": "sortie_parking", "point": [-9, 4], "angle": 270}


def _etage(admin, ids, zones=(), **corps) -> tuple[int, dict]:
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    return n, enregistrer_niveau(admin, n, list(zones), **corps)


def test_un_local_technique_porte_son_nom_et_sa_teinte(scene):
    _, admin, conseil, _, ids = scene
    n, _ = _etage(
        admin,
        ids,
        [
            zone_saisie("local_technique", 0, 0, 3, 3, nom=" Chaufferie "),
            zone_saisie("local_technique", 3, 0, 6, 3),
            #  Un nom n'a d'objet que sur un local technique.
            zone_saisie("couloir", 6, 0, 9, 3, nom="Inutile"),
        ],
    )
    servi = conseil.get(f"/plan/niveaux/{n}").json()
    assert [(z["nom"], z["libelle"], z["teinte"]) for z in servi["zones"]] == [
        ("Chaufferie", "Chaufferie", "local_technique"),
        ("", "Local technique", "local_technique"),
        ("", "Couloir", "commune"),
    ]
    assert [e["libelle"] for e in servi["legende"]] == ["Local technique", "Partie commune"]


def test_les_signes_se_relisent_et_la_legende_les_nomme_une_fois(scene):
    _, admin, conseil, _, ids = scene
    n, _ = _etage(admin, ids, signes=[SORTIE, EXTINCTEUR, {**EXTINCTEUR, "point": [5, 5]}])
    servi = conseil.get(f"/plan/niveaux/{n}").json()
    assert [(s["nature"], s["point"], s["angle"], s["texte"]) for s in servi["signes"]] == [
        ("sortie_parking", [-9, 4], 270, "Sortie"),
        #  Un extincteur ne montre aucune direction ; son point s'arrondit au centimètre.
        ("extincteur", [1, 2], 0, ""),
        ("extincteur", [5, 5], 0, ""),
    ]
    assert [c["libelle"] for c in servi["legende_signes"]] == ["Extincteur", "Sortie du parking"]
    anglais = conseil.get(f"/plan/niveaux/{n}", headers={"Accept-Language": "en"}).json()
    assert [c["libelle"] for c in anglais["legende_signes"]] == [
        "Fire extinguisher",
        "Car park exit",
    ]


def test_un_signe_hors_du_batiment_reste_dans_le_cadre(scene):
    _, admin, _, _, ids = scene
    _, servi = _etage(admin, ids, signes=[{**SORTIE, "point": [-14, 0]}])
    assert servi["cadre"][0] <= -14


def test_un_editeur_qui_ignore_les_signes_ne_les_efface_pas(scene):
    """Une page ouverte avant la livraison enregistre sans ce champ : le dessin les garde."""
    _, admin, _, _, ids = scene
    n, _ = _etage(admin, ids, signes=[EXTINCTEUR])
    assert len(enregistrer_niveau(admin, n, [])["signes"]) == 1
    assert enregistrer_niveau(admin, n, [], signes=[])["signes"] == []


def test_copier_un_niveau_reprend_les_noms_et_les_signes(scene):
    _, admin, _, _, ids = scene
    zones = [zone_saisie("local_technique", 0, 0, 3, 3, nom="Chaufferie")]
    n, modele = _etage(admin, ids, zones, signes=[EXTINCTEUR])
    copie = creer_niveau(admin, batiment_id=ids["bat1"], etage=2, copier_de=n)
    lu = admin.get(f"/plan/niveaux/{copie}").json()
    assert lu["zones"][0]["nom"] == "Chaufferie" and lu["signes"] == modele["signes"]


@pytest.mark.parametrize(
    "corps",
    [
        {"signes": [{**EXTINCTEUR, "nature": "inconnu"}]},
        {"signes": [{**SORTIE, "angle": 45}]},
        {"signes": [{**EXTINCTEUR, "point": [1e9, 0]}]},
        {"zones": [zone_saisie("local_technique", 0, 0, 3, 3, nom="x" * 41)]},
    ],
)
def test_ce_qui_ne_se_pose_pas(scene, corps):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    lu = admin.get(f"/plan/niveaux/{n}").json()
    envoi = {"revision": lu["revision"], "contours": lu["contours"], "zones": [], **corps}
    assert admin.put(f"/plan/niveaux/{n}", json=envoi).status_code == 422


def test_l_atelier_propose_chaque_signe_nomme(scene):
    _, admin, _, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    proposes = admin.get(f"/plan/niveaux/{n}/atelier").json()["signes"]
    assert [s["nature"] for s in proposes] == [n.value for n in NatureSigne]
    assert [s["nature"] for s in proposes if s["oriente"]] == ["sortie_parking"]
    assert set(LIBELLES_SIGNE) == set(NatureSigne)
