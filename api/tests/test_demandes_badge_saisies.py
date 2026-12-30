"""Le conseil saisit une demande de badge au nom d'un résident, et ouvre le site où le badge se
programme (#4370) : une demande reçue de vive voix ou par courriel suit le même parcours.

- elle est à celui qui en a besoin : c'est lui, et son lot, qu'on traite et qu'on facture ;
- il l'apprend, comme son bailleur ; celui qui l'a saisie ne se prévient pas lui-même ;
- ce que le conseil écrit en la saisissant reste au conseil.
"""

from __future__ import annotations

import pytest

from app.models.core import StatutUtilisateur, Utilisateur
from app.utils.demandes_acces.reglages import site_affiche
from tests.aides_demandes_acces import louer, regler, scene_fixture  # noqa: F401 — fixture
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`


def _saisir(scene, qui=None, attendu=201, **corps):
    corps = {
        "user_id": scene.proprio_id,
        "lot_id": scene.logement,
        "type": "vigik",
        "raison": "supplementaire",
        **corps,
    }
    r = (qui or scene.conseil).post("/acces/demandes", json=corps)
    assert r.status_code == attendu, r.text
    return r.json()


def test_la_demande_saisie_est_celle_du_resident_et_suit_le_parcours(scene):
    regler(scene)
    scene.badge(code="V-1", batiment=scene.batiment)
    lue = _saisir(scene, commentaire_cs="Demandé par téléphone.")
    assert (lue["user_id"], lue["lot_id"], lue["etape"]) == (
        scene.proprio_id,
        scene.logement,
        "stock",
    )
    assert (lue["saisie_par"], lue["disponibles"]) == ("Test DURAND", ["V-1"])
    #  Le commentaire du conseil reste au conseil ; le résident voit qui l'a enregistrée.
    assert (lue["commentaire_cs"], lue["commentaire"]) == ("Demandé par téléphone.", None)
    [suivie] = scene.proprio.get("/acces/mes-commandes").json()
    assert (suivie["id"], suivie["saisie_par_conseil"], suivie["motif"]) == (lue["id"], True, None)
    assert "téléphone" not in str(suivie)

    assert scene.jusqu_a_la_remise(lue["id"], "V-1")["etape"] == "facturation"


def test_celle_que_le_resident_fait_ne_se_dit_pas_saisie(scene):
    demande = scene.demander()["id"]
    assert scene.lire(demande)["saisie_par"] is None
    [suivie] = scene.proprio.get("/acces/mes-commandes").json()
    assert suivie["saisie_par_conseil"] is False


def test_le_resident_et_son_bailleur_l_apprennent_pas_celui_qui_la_saisit(scene):
    louer(scene)
    _saisir(scene, user_id=scene.locataire_id)
    [cloche] = scene.cloches(scene.locataire_id)
    assert cloche.titre == "Le conseil a enregistré votre demande de badge"
    assert "Vigik" in cloche.corps
    assert [n.titre for n in scene.cloches(scene.proprio_id)] == [
        "Votre locataire demande un badge : Vigik"
    ]
    assert scene.cloches(scene.conseil_id) == []


def test_le_courriel_au_conseil_ne_part_pas_a_celui_qui_la_saisit(scene, monkeypatch):
    partis: list = []

    async def _au_conseil(code, to_recipients, context, *_, **champs):
        partis.append((code, [d[1] for d in to_recipients]))

    monkeypatch.setattr("app.utils.email.send_email_group", _au_conseil)
    monkeypatch.setattr(
        "app.utils.demandes_acces.creation.membres_cs_notifiables",
        lambda _session: [(scene.conseil_id, "saisit@exemple.test"), (0, "autre@exemple.test")],
    )
    _saisir(scene)
    assert partis == [("vigik_commande_recue", ["autre@exemple.test"])]


def test_seul_le_conseil_saisit_pour_un_autre_et_pour_un_lot_qui_est_le_sien(scene):
    _saisir(scene, qui=scene.proprio, attendu=403)
    _saisir(scene, user_id=scene.locataire_id, attendu=409)  # il ne loue pas ce lot
    _saisir(scene, user_id=999_999, attendu=404)
    _saisir(scene, quantite=6, attendu=422)
    _saisir(scene, raison=None, attendu=422)  # sans lui, l'ancien badge resterait actif
    assert scene.conseil.get("/acces/demandes").json() == []


@pytest.mark.parametrize(
    "etat", [{"actif": False}, {"statut": StatutUtilisateur.admin_technique}], ids=str
)
def test_un_compte_ferme_ou_technique_ne_demande_rien(scene, etat):
    """Il ne lirait jamais la suite, et le syndic le facturerait."""
    with scene.session() as s:
        compte = s.get(Utilisateur, scene.proprio_id)
        for champ, valeur in etat.items():
            setattr(compte, champ, valeur)
        s.commit()
    refus = _saisir(scene, attendu=409)
    assert refus["detail"].startswith("Ce compte n'est pas ouvert")
    lots = scene.conseil.get(f"/acces/demandes/demandeurs/{scene.proprio_id}")
    assert lots.status_code == 409
    assert scene.conseil.get("/acces/demandes").json() == []
    #  L'écran ne le propose pas : la recherche le montre encore, mais le dit fermé.
    trouves = scene.admin.get("/admin/fiches/recherche?objet=personnes").json()["lignes"]
    assert {li["id"]: li["compte_ouvert"] for li in trouves}[scene.proprio_id] is False
    assert {li["id"]: li["compte_ouvert"] for li in trouves}[scene.locataire_id] is True


def test_avant_de_saisir_ses_lots_et_qui_paiera(scene):
    regler(scene)
    louer(scene)
    adresse = f"/acces/demandes/demandeurs/{scene.locataire_id}"
    lus = scene.conseil.get(adresse).json()
    assert [(li["id"], li["facture_au_bailleur"]) for li in lus["lots"]] == [(scene.logement, True)]
    assert {p["type"] for p in lus["prix"]} == {"vigik", "telecommande"}
    du_proprio = scene.conseil.get(f"/acces/demandes/demandeurs/{scene.proprio_id}").json()
    assert {li["id"]: li["facture_au_bailleur"] for li in du_proprio["lots"]} == {
        scene.logement: False,
        scene.place: False,
    }
    assert scene.proprio.get(adresse).status_code == 403


# ── Le site où le badge se programme ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("saisi", "nom", "url"),
    [
        ("", "", None),
        ("Intratone", "Intratone", None),
        (
            "https://www.exemple.test/fr/login",
            "exemple.test",
            "https://www.exemple.test/fr/login",
        ),
        ("Intratone https://exemple.test", "Intratone", "https://exemple.test"),
        ("Intratone : https://exemple.test/", "Intratone", "https://exemple.test/"),
        #  Ce qui n'est pas une adresse de site ne devient jamais un lien.
        ("javascript:alert(1)", "javascript:alert(1)", None),
        ("https://", "https://", None),
        ("https://banque.test@exemple.test", "https://banque.test@exemple.test", None),
    ],
)
def test_une_adresse_devient_un_lien_et_un_nom_court(saisi, nom, url):
    assert site_affiche(saisi) == (nom, url)


def test_l_etape_sert_le_lien_du_site_regle(scene):
    adresse = "https://www.exemple.test/fr/" + "a" * 60
    corps = {
        "site_telecommande": adresse,
        "stock_vigik": "commun",
        "seuil": 2,
    }
    assert scene.admin.put("/acces/reglages", json=corps).status_code == 200
    lue = scene.lire(scene.demander(lot=scene.place, type="telecommande")["id"])
    assert (lue["site"], lue["site_url"]) == ("exemple.test", adresse)
    vigik = scene.lire(scene.demander()["id"])
    assert (vigik["site"], vigik["site_url"]) == ("", None)
