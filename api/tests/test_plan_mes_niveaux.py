"""« Où se trouve mon lot » : chacun lit l'étage de SES lots, les voisins y sont muets (#3990).

La scène et ses gestes : `aides_plan_niveaux`. Le masquage se juge sur la réponse entière, pas
champ par champ : un champ ajouté demain ne doit rien laisser passer d'un voisin.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot, NatureLot
from app.models.core import RoleUtilisateur, StatutUtilisateur, TypeLien, UserLot
from tests.aides_http import client_http
from tests.aides_plan_niveaux import (  # noqa: F401 — la fixture `scene`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_du_plan,
    un_lot_dessine,
    zone_saisie,
)


def _etage(admin, ids) -> int:
    """`l1` et son balcon à gauche, le voisin `l2` et le sien à droite, les communs au milieu."""
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", -10, -5, -1, 5, ids["l1"], portes=[[-1, 0]]),
            zone_saisie("balcon", -10, 5, -5, 6.5, ids["l1"]),
            zone_saisie("lot", 1, -5, 10, 5, ids["l2"], portes=[[1, 0]]),
            zone_saisie("terrasse", 5, 5, 10, 6.5, ids["l2"]),
            zone_saisie("couloir", -1, -5, 1, 1),
            zone_saisie("local_technique", -1, 3, 1, 5, nom="Chaufferie"),
            zone_saisie("escalier", -1, 1, 0, 3),
            zone_saisie("ascenseur", 0, 1, 1, 3),
        ],
        orientations={"bas": "Rue"},
        signes=[{"nature": "extincteur", "point": [0, 0]}],
    )
    return n


def _compte(base, lots=(), actif=True, **champs):
    http, ident = client_http(base, RoleUtilisateur.résident, **champs)
    with Session(base) as s:
        for lot_id in lots:
            s.add(
                UserLot(user_id=ident, lot_id=lot_id, type_lien=TypeLien.propriétaire, actif=actif)
            )
        s.commit()
    return http, ident


def test_mon_lot_est_nomme_et_les_voisins_sont_muets(scene):
    base, admin, _, _, ids = scene
    n = _etage(admin, ids)
    http, _ = _compte(base, lots=[ids["l1"]])
    reponse = http.get("/plan/mes-niveaux")
    (niveau,) = reponse.json()
    assert (niveau["id"], niveau["lots"]) == (n, [ids["l1"]])
    mien, balcon, voisin, terrasse, couloir, technique, escalier, ascenseur = niveau["zones"]
    assert (escalier["libelle"], ascenseur["libelle"]) == ("ESC", "ASC")

    assert (mien["teinte"], mien["libelle"]) == ("mon_lot", "1")
    assert [x["nom_du_lot"] for x in mien["lots"]] == ["Logement 1 (lot\u00a0901)"]
    assert mien["seuils"] and [x["id"] for x in mien["lots"]] == [ids["l1"]]
    assert (balcon["teinte"], balcon["libelle"]) == ("mon_lot", "Balcon")
    for zone in (voisin, terrasse):
        assert zone["points"]
        assert (zone["teinte"], zone["libelle"], zone["seuils"], zone["lots"]) == (
            "autre_lot",
            "",
            [],
            [],
        )
    assert (couloir["teinte"], couloir["libelle"]) == ("commune", "Couloir")
    #  Un local technique ne se signale pas à toute la résidence.
    assert (technique["teinte"], technique["libelle"]) == ("commune", "")

    assert [(e["teinte"], e["libelle"]) for e in niveau["legende"]] == [
        ("mon_lot", "Mon lot"),
        ("autre_lot", "Autres lots"),
        ("escalier", "ESC : escalier"),
        ("ascenseur", "ASC : ascenseur"),
        ("commune", "Partie commune"),
    ]
    assert niveau["orientations"]["bas"] == "Rue"
    #  Un extincteur sert à tous : lui se montre (#3999).
    assert [s["libelle"] for s in niveau["signes"]] == ["Extincteur"]
    assert [s["libelle"] for s in niveau["legende_signes"]] == ["Extincteur"]

    #  Rien d'un voisin nulle part dans la réponse, et aucun champ de plus que ce qui se trace.
    with Session(base) as s:
        autre = s.get(Lot, ids["l2"])
        assert autre.numero not in reponse.text
    for tu in ("local_technique", "Chaufferie", "terrasse", '"nature":"lot"', "portes"):
        assert tu not in reponse.text.replace(" ", "")
    assert {c for z in niveau["zones"] for c in z} == {
        "id",
        "teinte",
        "libelle",
        "centre",
        "points",
        "seuils",
        "lots",
        "partagee",
    }
    assert not any(z["partagee"] for z in niveau["zones"])


def test_une_piece_partagee_le_dit_sans_dire_avec_qui(scene):
    """La cave de deux lots, dessinée d'un seul tenant : la mienne y est, l'écran dit que son
    emplacement exact n'est pas dessiné (#4022)."""
    base, admin, conseil, _, ids = scene
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    enregistrer_niveau(admin, n, [zone_saisie("lot", -10, -5, 0, 5, ids["l1"], ids["l2"])])
    seul, _ = _compte(base, lots=[ids["l1"]])
    reponse = seul.get("/plan/mes-niveaux")
    (zone,) = reponse.json()[0]["zones"]
    assert (zone["libelle"], zone["partagee"]) == ("1", True)
    assert [x["id"] for x in zone["lots"]] == [ids["l1"]] and "902" not in reponse.text
    #  À qui a les deux lots, la pièce est à lui ; le conseil les lit tous les deux.
    deux, _ = _compte(base, lots=[ids["l1"], ids["l2"]])
    assert deux.get("/plan/mes-niveaux").json()[0]["zones"][0]["partagee"] is False
    assert conseil.get(f"/plan/niveaux/{n}").json()["zones"][0]["partagee"] is False


def test_sans_lot_ou_sans_lien_actif_rien_n_est_servi(scene):
    base, admin, conseil, _, ids = scene
    _etage(admin, ids)
    delie, _ = _compte(base, lots=[ids["l1"]], actif=False)
    #  Le conseil lit le plan entier par sa route, jamais « mes lots » par son rôle.
    for http in (delie, conseil, admin):
        assert http.get("/plan/mes-niveaux").json() == []
    anonyme, _ = client_http(base, None)
    assert anonyme.get("/plan/mes-niveaux").status_code == 401


def test_un_etage_pas_dessine_ou_sans_mon_lot_ne_vient_pas(scene):
    base, admin, _, _, ids = scene
    un_lot_dessine(admin, ids)
    http, _ = _compte(base, lots=[ids["l2"], ids["l3"]])
    assert http.get("/plan/mes-niveaux").json() == []


@pytest.mark.parametrize(
    "statut, attendus",
    [(StatutBail.actif, 1), (StatutBail.en_cours_sortie, 1), (StatutBail.termine, 0)],
)
def test_un_locataire_voit_l_etage_de_son_bail_en_cours(scene, statut, attendus):
    """Un bail ne crée pas de lien au lot : sans lui, le locataire ne verrait rien."""
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    http, ident = _compte(base, statut=StatutUtilisateur.locataire)
    with Session(base) as s:
        s.add(
            LocationBail(
                lot_id=ids["l1"], locataire_id=ident, date_entree=date(2026, 1, 1), statut=statut
            )
        )
        s.commit()
        assert not s.exec(select(UserLot).where(UserLot.user_id == ident)).all()
    recu = http.get("/plan/mes-niveaux")
    assert recu.status_code == 200, recu.text
    assert len(recu.json()) == attendus


def test_deux_de_mes_lots_sur_le_meme_etage_sont_tous_deux_miens(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    http, _ = _compte(base, lots=[ids["l1"], ids["l2"]])
    (niveau,) = http.get("/plan/mes-niveaux").json()
    assert niveau["lots"] == sorted([ids["l1"], ids["l2"]])
    assert [e["teinte"] for e in niveau["legende"]] == [
        "mon_lot",
        "escalier",
        "ascenseur",
        "commune",
    ]
    libelles = [z["libelle"] for z in niveau["zones"]]
    assert libelles[:4] == ["1", "Balcon", "2", "Terrasse"]


def test_en_anglais_la_legende_et_le_lot_suivent(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    http, _ = _compte(base, lots=[ids["l1"]])
    (niveau,) = http.get("/plan/mes-niveaux", headers={"Accept-Language": "en"}).json()
    assert niveau["legende"][0]["libelle"] == "My unit"


def test_le_box_d_un_voisin_ne_se_devine_pas(scene):
    """Rien ne dit qu'une place voisine est fermée : ni teinte, ni légende, ni porte (#3992)."""
    base, admin, _, _, ids = scene
    with Session(base) as s:
        for lot in (s.get(Lot, ids["l1"]), s.get(Lot, ids["l2"])):
            lot.nature = NatureLot.parking
            s.add(lot)
        s.commit()
    _etage(admin, ids)
    moi, _ = _compte(base, [ids["l1"]])
    (servi,) = moi.get("/plan/mes-niveaux").json()
    voisin = servi["zones"][2]
    assert (voisin["teinte"], voisin["libelle"], voisin["seuils"]) == ("autre_lot", "", [])
    assert not {"box", "parking"} & {e["teinte"] for e in servi["legende"]}
