"""Traiter une demande de badge, étape par étape (#4370) : l'ordre, les refus, la clôture.

Ce que le lot promet :
- les étapes se suivent, et deux membres du conseil ne font pas la même deux fois ;
- le badge pris en stock est LA MÊME ligne du registre, qui change de mains ;
- la demande ne se dit terminée que si le syndic a reçu la facturation ;
- le ✓ et le ✗ d'un geste, que les apps publiées appellent, marchent toujours.

Les courriels et ce qu'ils disent : `test_demandes_badge_courriels.py`. Le stock :
`test_stock_badges.py`.
"""

from __future__ import annotations

import pytest

from app.models.core import StatutAcces
from app.models.validations import CommandeAcces
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_demandes_acces import SYNDIC, louer, regler, scene_fixture  # noqa: F401 — fixture
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`


def _objet(scene, type_acces, ident):
    with scene.session() as s:
        return s.get(type_acces.modele, ident)


def test_une_telecommande_du_stock_va_jusqu_au_dossier_termine(scene):
    regler(scene)
    reserve = scene.badge(TELECOMMANDE, "TC-1")
    demande = scene.demander(lot=scene.place, type="telecommande", raison="supplementaire")["id"]

    lue = scene.lire(demande)
    assert [e["cle"] for e in lue["etapes"]] == [
        "stock",
        "affectation",
        "site",
        "remise",
        "facturation",
    ]
    assert lue["etape"] == "stock"
    assert (lue["disponibles"], lue["site"]) == (["TC-1"], "Intratone")
    assert lue["montant_propose_centimes"] == 3267

    suite = scene.jusqu_a_la_remise(demande, "TC-1")
    assert suite["etape"] == "facturation"
    #  La même ligne du registre : elle a quitté le stock pour le lot et son porteur.
    objet = _objet(scene, TELECOMMANDE, reserve)
    assert (objet.lot_id, objet.user_id) == (scene.place, scene.proprio_id)
    assert scene.stock()[("telecommande", None)]["nombre"] == 0

    finie = scene.geste(demande, "facturation", montant_centimes=3267)
    assert (finie["statut"], finie["etape"], finie["montant_centimes"]) == ("acceptee", None, 3267)
    assert [e["fait_le"] is not None for e in finie["etapes"]] == [True] * 5
    assert [e["fait_par"] for e in finie["etapes"]] == ["Test DURAND"] * 5
    assert [a for a, _ in scene.recus("badge_facturation_syndic")] == [SYNDIC]
    assert len(scene.recus("badge_recap")) == 1


def test_les_etapes_se_suivent(scene):
    regler(scene)
    demande = scene.demander()["id"]
    remise = {"remis_par_nom": "Le gardien", "le": "2026-12-30", "lieu": "main_propre"}
    for etape, corps in [
        ("affectation", {}),
        ("site", {}),
        ("remise", remise),
        ("facturation", {"montant_centimes": 1200}),
        ("ancien", {"desactive": True}),
    ]:
        scene.geste(demande, etape, 409, **corps)
    scene.geste(demande, "codes", codes=["V-9"])
    scene.geste(demande, "affectation")
    #  Le second membre du conseil, écran ouvert depuis une heure.
    scene.geste(demande, "affectation", 409)
    scene.geste(demande, "codes", 409, codes=["V-10"])
    assert scene.courriels == []


def test_un_choix_se_corrige_tant_que_la_suite_attend(scene):
    regler(scene)
    demande = scene.demander()["id"]
    scene.geste(demande, "codes", codes=["V-9"])
    assert scene.geste(demande, "codes", codes=["V-10"])["codes"] == ["V-10"]
    scene.geste(demande, "affectation")
    scene.geste(demande, "site")
    scene.geste(demande, "remise", remis_par_nom="Le gardien", le="2026-12-29", lieu="main_propre")
    corrigee = scene.geste(
        demande, "remise", remis_par_nom="Le gardien", le="2026-12-30", lieu="main_propre"
    )
    assert corrigee["remis_le"] == "2026-12-30"


@pytest.mark.parametrize("raison", ["perte", "vol"])
def test_un_badge_perdu_se_desactive_d_abord(scene, raison):
    regler(scene)
    ancien = scene.badge(VIGIK, "V-1", lot=scene.logement, a=scene.proprio_id)
    ailleurs = scene.badge(VIGIK, "V-2", lot=scene.place)
    demande = scene.demander(raison=raison)["id"]
    lue = scene.lire(demande)
    assert (lue["etape"], [b["code"] for b in lue["remplacables"]]) == ("ancien", ["V-1"])

    scene.geste(demande, "codes", 409, codes=["V-9"])
    #  « Désactivé sur le lecteur » n'est pas facultatif : perdu ici, il ouvrirait encore.
    scene.geste(demande, "ancien", 422, objet_ids=[ancien], desactive=False)
    scene.geste(demande, "ancien", 422, objet_ids=[ailleurs], desactive=True)
    suite = scene.geste(demande, "ancien", objet_ids=[ancien], desactive=True)
    assert (suite["etape"], [b["code"] for b in suite["anciens"]]) == ("stock", ["V-1"])
    assert _objet(scene, VIGIK, ancien).statut == StatutAcces.perdu


def test_un_ancien_badge_absent_du_registre_ne_bloque_pas(scene):
    regler(scene)
    demande = scene.demander(raison="perte")["id"]
    assert scene.geste(demande, "ancien", objet_ids=[], desactive=True)["etape"] == "stock"


def test_un_code_ne_se_prend_pas_deux_fois(scene):
    regler(scene)
    scene.badge(VIGIK, "V-1", batiment=scene.batiment)
    scene.badge(VIGIK, "V-7", lot=scene.place, a=scene.proprio_id)
    premiere, seconde = scene.demander()["id"], scene.demander()["id"]
    scene.geste(premiere, "codes", codes=["V-1"])
    assert scene.lire(seconde)["disponibles"] == []
    scene.geste(seconde, "codes", 409, codes=["V-1"])  # choisi par la première
    scene.geste(seconde, "codes", 400, codes=["V-7"])  # déjà à quelqu'un
    #  Un code reçu pour cette demande, sans passer par le stock : il entre au registre.
    scene.geste(seconde, "codes", codes=["V-NEUF"])
    scene.geste(seconde, "affectation")
    lignes = scene.conseil.get("/acces/admin/vigiks").json()
    assert [li["lot_id"] for li in lignes if li["code"] == "V-NEUF"] == [scene.logement]


def test_il_faut_autant_de_codes_que_demande(scene):
    regler(scene)
    demande = scene.demander(quantite=2)["id"]
    scene.geste(demande, "codes", 422, codes=["V-1"])
    scene.geste(demande, "codes", 422, codes=["V-1", " V-1 "])
    assert scene.geste(demande, "codes", codes=["V-1", "V-2"])["montant_propose_centimes"] == 2400


def test_la_remise_dit_qui_quand_et_ou(scene):
    regler(scene)
    demande = scene.demander()["id"]
    scene.geste(demande, "codes", codes=["V-9"])
    scene.geste(demande, "affectation")
    scene.geste(demande, "site")
    bon = {"remis_par_id": scene.conseil_id, "le": "2026-12-30", "lieu": "bal_demandeur"}
    for faux in [
        {"remis_par_id": None},
        {"remis_par_nom": "Le gardien"},
        {"remis_par_id": scene.proprio_id},
        {"le": "2999-01-01"},
        {"lieu": "bal_bailleur"},  # le demandeur n'est pas locataire
    ]:
        scene.geste(demande, "remise", 422, **{**bon, **faux})
    scene.geste(demande, "remise", **bon)
    remise = [c for c in scene.cloches(scene.proprio_id) if "remis" in c.titre]
    assert [c.corps for c in remise] == [
        "Dans votre boîte aux lettres le 30/12/2026, par Test DURAND."
    ]
    #  Enregistrée deux fois à l'identique : la cloche ne sonne pas deux fois.
    scene.geste(demande, "remise", **bon)
    assert len([c for c in scene.cloches(scene.proprio_id) if "remis" in c.titre]) == 1


def test_une_demande_se_refuse_jusqu_a_l_affectation(scene):
    regler(scene)
    refusee, servie = scene.demander()["id"], scene.demander()["id"]
    scene.geste(refusee, "codes", codes=["V-1"])
    lue = scene.geste(refusee, "refus", motif="Déjà deux badges")
    assert (lue["statut"], lue["motif_refus"], lue["peut_refuser"]) == (
        "refusee",
        "Déjà deux badges",
        False,
    )
    assert [ctx["motif"] for _, ctx in scene.recus("vigik_refuse")] == ["Déjà deux badges"]
    #  Le code qu'elle retenait se rend.
    scene.geste(servie, "codes", codes=["V-1"])
    scene.geste(servie, "affectation")
    scene.geste(servie, "refus", 409, motif="Trop tard")


# ── La clôture ───────────────────────────────────────────────────────────────


def test_un_envoi_qui_echoue_laisse_la_demande_ouverte(scene):
    regler(scene)
    demande = scene.demander()["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    scene.refuse = True
    scene.geste(demande, "facturation", 502, montant_centimes=1200)
    lue = scene.lire(demande)
    assert (lue["statut"], lue["etape"], lue["montant_centimes"]) == (
        "en_attente",
        "facturation",
        None,
    )
    scene.refuse = False
    assert scene.geste(demande, "facturation", montant_centimes=1200)["statut"] == "acceptee"
    scene.geste(demande, "facturation", 409, montant_centimes=1200)
    assert len(scene.recus("badge_facturation_syndic")) == 1


def test_sans_syndic_ou_sans_messagerie_le_dossier_se_termine_quand_meme(scene, monkeypatch):
    regler(scene)
    demande = scene.demander()["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    monkeypatch.setattr("app.utils.email.envoi_actif", lambda _session: False)
    assert scene.lire(demande)["envoi_impossible"]
    scene.geste(demande, "facturation", 409, montant_centimes=1200)
    finie = scene.geste(demande, "facturation", sans_envoi=True, montant_centimes=1200)
    assert finie["statut"] == "acceptee"
    assert scene.recus("badge_facturation_syndic") == []


def test_le_geste_des_apps_publiees_accepte_toujours(scene):
    regler(scene)
    demande = scene.demander()["id"]
    r = scene.conseil.post(
        f"/admin/commandes-acces/{demande}/traiter", json={"action": "accepter", "codes": ["V-1"]}
    )
    assert r.status_code == 200, r.text
    with scene.session() as s:
        assert s.get(CommandeAcces, demande).statut.value == "acceptee"
    #  Acceptée d'un geste : elle n'attend plus aucune étape.
    scene.geste(demande, "codes", 409, codes=["V-2"])


# ── Qui ──────────────────────────────────────────────────────────────────────


def test_un_resident_ne_lit_ni_ne_traite_les_demandes(scene):
    regler(scene)
    demande = scene.demander()["id"]
    for chemin in ("/acces/demandes", f"/acces/demandes/{demande}", "/acces/stock"):
        assert scene.proprio.get(chemin).status_code == 403, chemin
    r = scene.proprio.post(f"/acces/demandes/{demande}/affectation")
    assert r.status_code == 403
    case = {"type": "vigik", "batiment_id": scene.batiment, "codes": "V-9"}
    assert scene.proprio.post("/acces/stock", json={"entrees": [case]}).status_code == 403


def test_le_demandeur_suit_sa_demande_sans_le_commentaire_du_conseil(scene):
    regler(scene)
    demande = scene.demander(motif="Je suis là le soir")["id"]
    r = scene.conseil.put(
        f"/acces/demandes/{demande}/commentaire", json={"commentaire": "Déjà relancé en mai"}
    )
    assert r.json()["commentaire_cs"] == "Déjà relancé en mai"

    def suivie() -> dict:
        r = scene.proprio.get("/acces/mes-commandes")
        assert "relancé" not in r.text
        return r.json()[0]

    assert (suivie()["suivi"], suivie()["motif"]) == ("recue", "Je suis là le soir")
    scene.geste(demande, "codes", codes=["V-9"])
    #  Choisi, pas encore à son nom : le code ne se dit pas.
    assert (suivie()["suivi"], suivie()["codes"]) == ("en_preparation", [])
    scene.geste(demande, "affectation")
    scene.geste(demande, "site")
    scene.geste(demande, "remise", remis_par_nom="Le gardien", le="2026-12-30", lieu="main_propre")
    assert (suivie()["suivi"], suivie()["codes"]) == ("remise", ["V-9"])
    assert suivie()["remise"] == "En main propre le 30/12/2026, par Le gardien."


def test_un_locataire_sait_que_son_bailleur_paiera(scene):
    regler(scene)
    louer(scene)
    lire = lambda http: http.get(  # noqa: E731
        "/acces/commandes/conditions", params={"lot_id": scene.logement}
    ).json()
    assert lire(scene.locataire)["facture_au_bailleur"] is True
    assert lire(scene.proprio)["facture_au_bailleur"] is False
    assert {p["type"]: p["prix_centimes"] for p in lire(scene.locataire)["prix"]} == {
        "vigik": 1200,
        "telecommande": 3267,
    }
    demande = scene.demander(scene.locataire, motif="Pour ma sœur")
    (cloche,) = [c for c in scene.cloches(scene.proprio_id) if "locataire" in c.titre]
    assert "Le syndic vous le facturera." in cloche.corps and "sœur" not in cloche.corps
    assert scene.lire(demande["id"])["locataire"] is True


def test_la_fiche_d_une_personne_dit_ou_en_est_sa_demande(scene):
    """La fiche du conseil, et celle que la personne lit d'elle-même : l'étape, son rang."""
    demande = scene.demander()["id"]
    scene.badge(code="V-7", batiment=scene.batiment)
    scene.geste(demande, "codes", codes=["V-7"])
    fiche = scene.conseil.get(f"/admin/fiches/personnes/{scene.proprio_id}").json()
    sienne = scene.proprio.get("/ma-fiche").json()
    for lue in (fiche, sienne):
        [commande] = lue["commandes"]
        assert (commande["etape"], commande["rang"], commande["total"]) == ("affectation", 2, 5)
