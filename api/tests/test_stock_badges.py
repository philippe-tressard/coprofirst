"""Le stock de badges (#4370) : un compte n'existe que si quelqu'un l'a fait.

- Un bâtiment que personne n'a compté est « à initialiser », jamais à zéro, et n'alerte pas.
- L'alerte sonne une fois au seuil, et se réarme quand le stock remonte.
- Le stock envoyé au syndic est complet, sans aucun nom.
- Un badge en stock reste une ligne du registre comme une autre : le crayon (conseil) et la
  corbeille (administrateur) y marchent comme avant.
"""

from __future__ import annotations

import pytest
from sqlmodel import select

from app.models.acces import PersonneExterieure, Telecommande
from app.models.copropriete import Lot
from app.models.core import StatutImport
from app.utils.demandes_acces.reglages import COMMUN
from app.utils.demandes_acces.stock import DETENTEURS, codes_du_texte, est_en_stock, reserve
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_affaire import _prestataire
from tests.aides_badges import _copro_du_fichier, _ligne
from tests.aides_demandes_acces import (  # noqa: F401 — `scene_fixture`, la fixture
    SYNDIC,
    corps_rendu,
    regler,
    scene_fixture,
)
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

_ALERTE = "Stock de badges bas"


def _alertes(scene) -> list[str]:
    return [c.corps for c in scene.cloches(scene.conseil_id) if c.titre.startswith(_ALERTE)]


def test_un_code_par_ligne_virgules_et_espaces_admis():
    assert codes_du_texte(" V-1\nV-2, V-3 ;V-4\r\n\n  V  5 ") == ["V-1", "V-2", "V-3", "V-4", "V 5"]


def test_un_stock_jamais_compte_n_est_pas_a_zero(scene):
    regler(scene)
    lignes = scene.stock()
    vigiks = [li for (t, b), li in lignes.items() if t == "vigik"]
    assert len(vigiks) == 4 and not any(li["compte"] or li["bas"] for li in vigiks)
    assert scene.conseil.get("/acces/stock").json()["a_initialiser"] is True
    assert _alertes(scene) == []


def test_une_case_vide_note_zero_et_compte(scene):
    regler(scene)
    scene.compter("", batiment=scene.autre)
    ligne = scene.stock()[("vigik", scene.autre)]
    assert (ligne["compte"], ligne["nombre"], ligne["bas"]) == (True, 0, True)
    assert scene.stock()[("vigik", scene.batiment)]["compte"] is False


def test_les_codes_deja_connus_sont_laisses_de_cote(scene):
    regler(scene)
    scene.badge(VIGIK, "V-PRIS", lot=scene.logement, a=scene.proprio_id)
    scene.badge(VIGIK, "V-RESERVE", batiment=scene.batiment)
    corps = {
        "entrees": [
            {
                "type": "vigik",
                "batiment_id": scene.batiment,
                "codes": "V-1\nV-1\nV-PRIS\nV-RESERVE",
            },
            {"type": "vigik", "batiment_id": scene.autre, "codes": "V-1\nV-2"},
        ],
        "verifier": True,
    }
    premier, second = scene.conseil.post("/acces/stock", json=corps).json()["entrees"]
    assert premier["nouveaux"] == ["V-1"]
    assert [(e["code"], e["motif"]) for e in premier["ecartes"]] == [
        ("V-1", "double"),
        ("V-PRIS", "attribue"),
        ("V-RESERVE", "en_stock"),
    ]
    assert "martin" in premier["ecartes"][1]["precision"].lower()
    assert [(e["code"], e["motif"]) for e in second["ecartes"]] == [("V-1", "autre_case")]
    #  « Vérifier » n'a rien écrit ; enregistrer pose les nouveaux, une fois.
    assert scene.stock()[("vigik", scene.batiment)]["nombre"] == 1
    r = scene.conseil.post("/acces/stock", json={**corps, "verifier": False})
    assert r.status_code == 200, r.text
    stock = scene.stock()
    assert stock[("vigik", scene.batiment)]["nombre"] == 2
    assert stock[("vigik", scene.autre)]["nombre"] == 1


def _importer(scene, type_acces, code: str) -> int:
    """La ligne du fichier du syndic, au nom de Martin, pour son logement ou sa place."""
    lot = scene.logement if type_acces is VIGIK else scene.place
    with scene.session() as s:
        if type_acces is TELECOMMANDE:
            _copro_du_fichier(s, "MARTIN", s.get(Lot, lot))
        adresse = {"batiment_raw": "2", "appartement_raw": "214"} if type_acces is VIGIK else {}
        ligne = _ligne(s, type_acces, code=code, nom="MARTIN", lot=s.get(Lot, lot), **adresse)
        return ligne.id


def _ligne_importee(scene, type_acces) -> tuple:
    with scene.session() as s:
        ligne = s.exec(select(type_acces.modele_import)).one()
        return ligne.statut, ligne.lot_id, getattr(ligne, type_acces.colonne_import)


_DEUX_TYPES = pytest.mark.parametrize("type_acces", [VIGIK, TELECOMMANDE], ids=lambda t: t.cle)


@_DEUX_TYPES
def test_un_code_que_le_fichier_du_syndic_donne_a_quelqu_un_n_entre_pas_en_stock(scene, type_acces):
    """Sa ligne attend d'être rattachée : le badge est en main de quelqu'un, pas en réserve."""
    regler(scene)
    _importer(scene, type_acces, "C-ATTENDU")
    batiment = scene.batiment if type_acces is VIGIK else None
    lu = scene.compter("C-ATTENDU", batiment=batiment, type=type_acces.cle)["entrees"][0]
    assert lu["nouveaux"] == []
    assert [(e["motif"], e["precision"]) for e in lu["ecartes"]] == [("attribue", "MARTIN")]
    assert _ligne_importee(scene, type_acces)[0] == StatutImport.en_attente


@_DEUX_TYPES
def test_un_badge_supprime_revient_en_stock_et_y_reste(scene, type_acces):
    """Supprimé du registre, il laissait sa ligne du fichier au nom de l'ancien porteur : le code
    était « déjà au nom de » quelqu'un que la liste ne montrait plus. En réserve, « Rapprocher »
    puis « Rattacher » ne le rendent pas à l'ancien lot."""
    regler(scene)
    imports = "imports-vigik" if type_acces is VIGIK else "imports"
    batiment = scene.batiment if type_acces is VIGIK else None

    def compter() -> dict:
        return scene.compter("C-RENDU", batiment=batiment, type=type_acces.cle)["entrees"][0]

    ligne = _importer(scene, type_acces, "C-RENDU")
    assert scene.admin.post(f"/acces/admin/{imports}/{ligne}/resoudre").status_code == 200
    badge = _ligne_importee(scene, type_acces)[2]
    #  Tant que le registre le donne à quelqu'un, il ne revient pas ; l'en retirer est à l'administrateur.
    assert compter()["nouveaux"] == []
    adresse = f"/acces/admin/{type_acces.cle}/{badge}"
    assert scene.conseil.delete(adresse).status_code == 403
    assert scene.admin.delete(adresse).status_code == 204
    lu = compter()
    assert (lu["nouveaux"], lu["ecartes"]) == (["C-RENDU"], [])

    assert scene.admin.post(f"/acces/admin/{imports}/auto-match").status_code == 200
    r = scene.admin.post(f"/acces/admin/{imports}/rattacher")
    assert (r.status_code, r.json()["rattachees"]) == (200, 0)
    assert scene.stock()[(type_acces.cle, batiment)]["nombre"] == 1
    statut, lot, _badge = _ligne_importee(scene, type_acces)
    assert (statut, lot) == (StatutImport.resolu, None)


def test_une_case_designe_un_stock_qui_existe(scene):
    regler(scene)
    for case in [
        {"type": "vigik", "codes": "V-1"},  # quel bâtiment ?
        {"type": "telecommande", "batiment_id": scene.batiment, "codes": "TC-1"},
    ]:
        assert scene.conseil.post("/acces/stock", json={"entrees": [case]}).status_code == 422


@pytest.mark.parametrize("champ", DETENTEURS)
def test_un_badge_que_quelqu_un_detient_n_est_pas_en_reserve(scene, champ):
    """Chacun des détenteurs du modèle, et pour la liste comme pour UN badge. Une personne
    extérieure sans lot se refuse à la saisie : la réserve ne compte pas là-dessus."""
    scene.badge(TELECOMMANDE, "T-1")
    with scene.session() as s:
        infirmiere = PersonneExterieure(fonction="Infirmière", nom="Inès DUPONT")
        s.add(infirmiere)
        s.flush()
        detenteurs = {
            "lot_id": scene.logement,
            "user_id": scene.proprio_id,
            "prestataire_id": _prestataire(s).id,
            "personne_exterieure_id": infirmiere.id,
        }
        assert set(detenteurs) == set(DETENTEURS)
        pris = Telecommande(code="T-2", **{champ: detenteurs[champ]})
        s.add(pris)
        s.commit()
        assert [b.code for b in reserve(s, TELECOMMANDE.cle)] == ["T-1"]
        assert not est_en_stock(pris)


def test_les_detenteurs_sont_ceux_du_modele():
    """Une main de plus au modèle (`_ObjetAcces`) : la réserve doit l'apprendre."""
    cles = {c.name for c in Telecommande.__table__.columns if c.foreign_keys}
    assert cles - {"bail_id", "modifie_par_id"} == set(DETENTEURS)


def test_un_vigik_d_un_autre_batiment_ne_se_propose_pas(scene):
    regler(scene)
    scene.compter("V-2", batiment=scene.batiment)
    scene.compter("V-3", batiment=scene.autre)
    demande = scene.demander()["id"]
    assert scene.lire(demande)["disponibles"] == ["V-2"]
    regler(scene, stock_vigik=COMMUN)
    assert scene.lire(demande)["disponibles"] == ["V-2", "V-3"]
    lignes = scene.stock()
    assert [k for k in lignes if k[0] == "vigik"] == [("vigik", None)]
    assert lignes[("vigik", None)]["nombre"] == 2


def test_l_alerte_sonne_une_fois_et_se_rearme(scene):
    regler(scene)
    scene.compter("V-1\nV-2\nV-3\nV-4", batiment=scene.batiment)
    assert _alertes(scene) == []

    def servir(code: str) -> None:
        demande = scene.demander()["id"]
        scene.geste(demande, "codes", codes=[code])
        scene.geste(demande, "affectation")

    servir("V-1")
    assert _alertes(scene) == []
    servir("V-2")  # il en reste deux
    assert len(_alertes(scene)) == 1 and "bât. 2 (2)" in _alertes(scene)[0]
    servir("V-3")
    assert len(_alertes(scene)) == 1
    scene.compter("V-5\nV-6\nV-7", batiment=scene.batiment)  # quatre : réarmée
    servir("V-4")
    servir("V-5")
    assert len(_alertes(scene)) == 2


def test_une_demande_en_attente_se_compte_avec_le_stock(scene):
    regler(scene)
    scene.compter("", batiment=scene.batiment)
    scene.demander()
    assert scene.stock()[("vigik", scene.batiment)]["en_attente"] == 1


def test_le_stock_envoye_au_syndic_est_complet_et_sans_nom(scene):
    regler(scene)
    scene.badge(TELECOMMANDE, "TC-1")
    scene.compter("V-1\nV-2\nV-3", batiment=scene.batiment)
    scene.compter("", batiment=scene.autre)
    scene.demander(motif="Commentaire du demandeur")
    r = scene.conseil.get("/acces/stock/apercu")
    assert r.status_code == 200 and scene.courriels == []

    r = scene.conseil.post("/acces/stock/envoi")
    assert r.status_code == 200 and r.json()["dernier_envoi_le"], r.text
    ((adresse, ctx),) = scene.recus("badge_stock_syndic")
    corps = corps_rendu("badge_stock_syndic", ctx)
    assert adresse == SYNDIC
    for attendu in ("Télécommandes", "bât. 1", "bât. 2", "bât. 3", "bât. 4"):
        assert attendu in corps, attendu
    for interdit in ("Martin", "MARTIN", "Commentaire", "V-1"):
        assert interdit not in corps, interdit


def test_un_envoi_refuse_ne_se_note_pas(scene):
    regler(scene)
    scene.compter("V-1", batiment=scene.batiment)
    scene.refuse = True
    assert scene.conseil.post("/acces/stock/envoi").status_code == 502
    assert scene.conseil.get("/acces/stock").json()["dernier_envoi_le"] is None


# ── Le crayon et la corbeille ────────────────────────────────────────────────


def test_un_badge_en_stock_se_corrige_et_se_supprime_comme_les_autres(scene):
    """« La liste des Vigik et TC doit toujours être éditable comme actuellement »."""
    regler(scene)
    scene.compter("V-1\nV-2\nV-3", batiment=scene.batiment)
    lignes = {li["code"]: li for li in scene.conseil.get("/acces/admin/vigiks").json()}
    assert {"V-1", "V-2", "V-3"} <= set(lignes)
    ident = lignes["V-1"]["id"]
    r = scene.conseil.patch(f"/acces/admin/vigik/{ident}", json={"code": "V-1B", "lot_id": None})
    assert r.status_code == 200, r.text
    assert "V-1B" in {li["code"] for li in scene.conseil.get("/acces/admin/vigiks").json()}

    chemin = f"/acces/admin/vigik/{ident}"
    assert scene.conseil.delete(chemin).status_code == 403
    assert scene.admin.delete(chemin).status_code == 204
    assert ident not in {li["id"] for li in scene.conseil.get("/acces/admin/vigiks").json()}


def test_corriger_un_badge_hors_du_parcours_compte_aussi(scene):
    """Un Vigik donné par le crayon sort du stock : l'alerte sonne comme par une demande."""
    regler(scene)
    scene.compter("V-1\nV-2\nV-3", batiment=scene.batiment)
    ident = next(
        li["id"] for li in scene.conseil.get("/acces/admin/vigiks").json() if li["code"] == "V-1"
    )
    r = scene.conseil.patch(
        f"/acces/admin/vigik/{ident}", json={"code": "V-1", "lot_id": scene.logement}
    )
    assert r.status_code == 200, r.text
    assert scene.stock()[("vigik", scene.batiment)]["nombre"] == 2
    assert len(_alertes(scene)) == 1


# ── Les réglages ─────────────────────────────────────────────────────────────


def test_les_reglages_se_lisent_au_conseil_et_se_changent_a_l_administration(scene):
    corps = {
        "prix_vigik_centimes": 1500,
        "prix_telecommande_centimes": None,
        "site_vigik": " ",
        "site_telecommande": "Intratone",
        "stock_vigik": "commun",
        "seuil": 3,
    }
    assert scene.conseil.put("/acces/reglages", json=corps).status_code == 403
    r = scene.admin.put("/acces/reglages", json=corps)
    assert r.status_code == 200, r.text
    assert scene.conseil.get("/acces/reglages").json() == {**corps, "site_vigik": ""}
    assert scene.admin.put("/acces/reglages", json={**corps, "seuil": -1}).status_code == 422
    #  La table de configuration ne contourne pas la route, qui borne et type.
    r = scene.admin.put("/config", json={"acces_stock_seuil": "abc"})
    assert r.status_code in (400, 422), r.text
