"""Le conseil saisit une demande de badge pour une personne SANS compte (#4370) : un locataire que
seul son bail décrit, un propriétaire que seul le fichier des lots nomme.

- elle suit le même parcours, et le propriétaire du lot paie ;
- rien ne lui est envoyé, même si son bail porte une adresse ; son bailleur l'apprend ;
- son nom ne survit pas à la demande, qui s'efface en entier un an après sa fin.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import NatureLot
from app.models.core import RoleUtilisateur, StatutUtilisateur
from app.models.demandes_acces import EtapeDemandeAcces
from app.models.lot_import import LotImport
from app.models.notifications import Notification
from app.models.validations import CommandeAcces, StatutCommande
from app.utils import horloge
from app.utils.demandes_acces.conservation import purger
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.suppression_compte import supprimer_compte
from app.utils.types_acces import VIGIK
from tests.aides_badges import lot_de_nature
from tests.aides_demandes_acces import (  # noqa: F401 — fixture
    SYNDIC,
    corps_rendu,
    regler,
    scene_fixture,
)
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import (  # noqa: F401 — la fixture `moteur`
    client_http,
    moteur_et_batiments_fixture,
)

pytestmark = pytest.mark.usefixtures("heure_hostile")

LOCATAIRE, PROPRIETAIRE = "Claire MOREL", "Paul RENARD"


def louer_sans_compte(scene, *, lot=None, bailleur=True) -> int:
    with scene.session() as s:
        bail = LocationBail(
            lot_id=lot or scene.logement,
            bailleur_id=scene.proprio_id if bailleur else None,
            locataire_prenom="Claire",
            locataire_nom="Morel",
            locataire_email="claire.morel@exemple.test",
            date_entree=il_y_a_jours(100).date(),
        )
        s.add(bail)
        s.commit()
        return bail.id


def posseder_sans_compte(scene, numero="112") -> int:
    """Un lot que seul le fichier du syndic donne à son propriétaire."""
    with scene.session() as s:
        lot = lot_de_nature(s, numero, NatureLot.logement, batiment_id=scene.batiment)
        s.add(
            LotImport(numero=numero, type_raw="AP", nom_coproprietaire="RENARD Paul", lot_id=lot.id)
        )
        s.commit()
        return lot.id


def saisir(scene, reference, lot, attendu=201, qui=None, **corps):
    r = (qui or scene.conseil).post(
        "/acces/demandes",
        json={
            "fiche_sans_compte": reference,
            "lot_id": lot,
            "type": "vigik",
            "raison": "supplementaire",
            **corps,
        },
    )
    assert r.status_code == attendu, r.text
    return r.json()


def _notifications(scene) -> list[int]:
    with scene.session() as s:
        return list(s.exec(select(Notification.id)).all())


def _lots(scene, reference, qui=None):
    return (qui or scene.conseil).get(f"/acces/demandes/demandeurs-sans-compte/{reference}")


# ── Le locataire que son bail décrit ─────────────────────────────────────────


def test_le_badge_d_un_locataire_sans_compte_va_a_son_bail_et_son_bailleur_paie(scene):
    regler(scene)
    bail = louer_sans_compte(scene)
    scene.badge(code="V-1", batiment=scene.batiment)
    [lot] = _lots(scene, f"bail-{bail}").json()["lots"]
    assert (lot["id"], lot["facture_au_bailleur"]) == (scene.logement, True)

    lue = saisir(scene, f"bail-{bail}", scene.logement)
    assert (lue["demandeur_nom"], lue["sans_compte"], lue["user_id"]) == (LOCATAIRE, True, 0)
    assert (lue["locataire"], lue["proprietaire_nom"], lue["etape"]) == (
        True,
        "Test MARTIN",
        "stock",
    )
    demande = lue["id"]
    #  « Dans la boîte aux lettres de votre bailleur » lui est ouvert, comme à tout locataire.
    assert scene.jusqu_a_la_remise(demande, "V-1", lieu="bal_bailleur")["etape"] == "facturation"
    with scene.session() as s:
        badge = s.exec(select(VIGIK.modele).where(VIGIK.modele.code == "V-1")).one()
        assert (badge.lot_id, badge.user_id, badge.bail_id, badge.chez_locataire) == (
            scene.logement,
            None,
            bail,
            True,
        )

    close = scene.geste(demande, "facturation", montant_centimes=1200)
    assert close["statut"] == "acceptee"
    [(adresse, ctx)] = scene.recus("badge_facturation_syndic")
    corps = corps_rendu("badge_facturation_syndic", ctx)
    assert adresse == SYNDIC and "Test MARTIN" in corps and LOCATAIRE in corps
    #  Le récap va au bailleur seul : personne n'écrit à l'adresse que porte le bail.
    [(lu_par, recap)] = scene.recus("badge_recap")
    assert LOCATAIRE in corps_rendu("badge_recap", recap)
    assert "claire.morel@exemple.test" not in {a for _, a, _ in scene.courriels}
    assert close["recap_a"] == ["Test MARTIN"] and lu_par


def test_son_bailleur_et_le_conseil_l_apprennent(scene):
    bail = louer_sans_compte(scene)
    saisir(scene, f"bail-{bail}", scene.logement)
    [cloche] = scene.cloches(scene.proprio_id)
    assert cloche.titre == "Votre locataire demande un badge : Vigik"
    assert cloche.corps.startswith(LOCATAIRE)
    assert scene.cloches(scene.conseil_id) == []


def test_un_locataire_parti_ne_recoit_plus_de_badge_mais_son_bailleur_paie_celui_qu_il_a(scene):
    regler(scene)
    bail = louer_sans_compte(scene)
    posee, attendue = (saisir(scene, f"bail-{bail}", scene.logement)["id"] for _ in range(2))
    scene.jusqu_a_la_remise(posee, "V-1")
    with scene.session() as s:
        s.get(LocationBail, bail).statut = StatutBail.termine
        s.commit()
    scene.geste(attendue, "codes", attendu=409, codes=["V-2"])
    lue = scene.lire(posee)
    assert (lue["locataire"], lue["proprietaire_nom"]) == (True, "Test MARTIN")
    #  Son bailleur supprimé, son bail part avec lui : le locataire ne devient pas le payeur.
    with scene.session() as s:
        s.delete(s.get(LocationBail, bail))
        s.commit()
    lue = scene.lire(posee)
    assert (lue["demandeur_nom"], lue["locataire"], lue["proprietaire_nom"]) == (
        LOCATAIRE,
        True,
        "Test MARTIN",
    )


# ── Le propriétaire que le fichier des lots nomme ────────────────────────────


def test_un_proprietaire_sans_compte_paie_son_badge_et_ne_recoit_rien(scene):
    regler(scene)
    lot = posseder_sans_compte(scene)
    [lu] = _lots(scene, f"fichier-{lot}").json()["lots"]
    assert (lu["id"], lu["facture_au_bailleur"]) == (lot, False)
    lue = saisir(scene, f"fichier-{lot}", lot)
    assert (lue["demandeur_nom"], lue["locataire"], lue["proprietaire_nom"]) == (
        PROPRIETAIRE,
        False,
        PROPRIETAIRE,
    )
    demande = lue["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    #  Personne à qui l'envoyer : l'aperçu le dit au lieu de montrer un courriel qui ne part pas.
    assert scene.conseil.get(f"/acces/demandes/{demande}/recap/apercu").status_code == 409
    close = scene.geste(demande, "facturation", montant_centimes=1200)
    assert (close["statut"], close["recap_a"]) == ("acceptee", [])
    assert scene.recus("badge_recap") == []
    [(_, ctx)] = scene.recus("badge_facturation_syndic")
    assert PROPRIETAIRE in corps_rendu("badge_facturation_syndic", ctx)
    with scene.session() as s:
        badge = s.exec(select(VIGIK.modele).where(VIGIK.modele.code == "V-9")).one()
        assert (badge.lot_id, badge.user_id, badge.chez_locataire) == (lot, None, False)


def test_la_perte_ne_propose_que_les_badges_de_son_lot(scene):
    """Sans compte, « à cette personne » ne veut pas dire « à personne » : ni le stock, ni les
    badges des autres lots ne se désactivent ici."""
    lot = posseder_sans_compte(scene)
    scene.badge(code="STOCK", batiment=scene.batiment)
    scene.badge(code="AUTRE", lot=scene.logement)
    scene.badge(code="SIEN", lot=lot)
    lue = saisir(scene, f"fichier-{lot}", lot, raison="perte")
    assert [b["code"] for b in lue["remplacables"]] == ["SIEN"]
    assert [b["code"] for b in lue["badges"]] == ["SIEN"]


def test_un_refus_et_une_liste_a_verifier_n_ecrivent_a_personne(scene):
    lot = posseder_sans_compte(scene)
    demande = saisir(scene, f"fichier-{lot}", lot)["id"]
    avant = _notifications(scene)
    scene.geste(demande, "liste", attendu=409)
    assert scene.geste(demande, "refus", motif="Déjà quatre badges.")["statut"] == "refusee"
    assert (scene.courriels, _notifications(scene)) == ([], avant)


# ── Qui saisit, pour qui ─────────────────────────────────────────────────────


def test_le_conseil_seul_et_pour_un_lot_qui_est_le_sien(scene):
    lot = posseder_sans_compte(scene)
    reference = f"fichier-{lot}"
    saisir(scene, reference, lot, qui=scene.proprio, attendu=403)
    assert _lots(scene, reference, qui=scene.proprio).status_code == 403
    saisir(scene, reference, scene.logement, attendu=409)
    saisir(scene, "bail-999", lot, attendu=404)
    saisir(scene, "n'importe quoi", lot, attendu=422)
    assert _lots(scene, "bail-999").status_code == 404
    #  L'un ou l'autre, jamais les deux ni aucun.
    saisir(scene, reference, lot, user_id=scene.proprio_id, attendu=422)
    saisir(scene, None, lot, attendu=422)
    assert scene.conseil.get("/acces/demandes").json() == []


def test_le_bail_qui_attend_un_depart_ne_donne_pas_encore_de_badge(scene):
    with scene.session() as s:
        jour = horloge.aujourd_hui() + timedelta(days=20)
        s.add(
            LocationBail(
                lot_id=scene.logement,
                bailleur_id=scene.proprio_id,
                locataire_nom="Perrin",
                date_entree=il_y_a_jours(400).date(),
                date_sortie_reelle=jour,
            )
        )
        s.commit()
        suivant = LocationBail(
            lot_id=scene.logement,
            bailleur_id=scene.proprio_id,
            locataire_nom="Morel",
            date_entree=jour,
        )
        s.add(suivant)
        s.commit()
        reference = f"bail-{suivant.id}"
    assert _lots(scene, reference).status_code == 404
    #  La recherche le dit : l'écran ne propose que ceux à qui un badge peut être demandé.
    trouves = scene.conseil.get("/admin/fiches/recherche?objet=personnes").json()["lignes"]
    attendent = {li["titre"]: li["attend_son_entree"] for li in trouves if li["sans_compte"]}
    assert attendent == {"PERRIN": False, "MOREL": True}


# ── La personne s'inscrit ────────────────────────────────────────────────────


def _inscrire(scene, bail: int, prenom: str, nom: str) -> tuple[TestClient, int]:
    """Ce compte devient le locataire du bail, comme à une inscription."""
    client, ident = client_http(
        scene.moteur,
        RoleUtilisateur.résident,
        prenom=prenom,
        nom=nom,
        statut=StatutUtilisateur.locataire,
    )
    with scene.session() as s:
        rattacher_compte(s.get(LocationBail, bail), ident, inscription=True)
        s.commit()
    return client, ident


def test_inscrite_elle_retrouve_ses_demandes_et_son_compte_les_emporte(scene):
    """Le bail est à son compte : ses demandes aussi, closes comprises, et leur nom saisi s'efface."""
    regler(scene)
    bail = louer_sans_compte(scene)
    close, ouverte = (saisir(scene, f"bail-{bail}", scene.logement)["id"] for _ in range(2))
    scene.jusqu_a_la_remise(close, "V-1")
    scene.geste(close, "facturation", montant_centimes=1200)
    d_un_autre = saisir(scene, f"fichier-{(lot := posseder_sans_compte(scene))}", lot)["id"]
    claire, compte = _inscrire(scene, bail, "Claire", "Morel")
    with scene.session() as s:
        siennes = {d: s.get(CommandeAcces, d) for d in (close, ouverte)}
        assert {(d.user_id, d.demandeur_nom) for d in siennes.values()} == {(compte, None)}
        autre = s.get(CommandeAcces, d_un_autre)
        assert (autre.user_id, autre.demandeur_nom) == (None, PROPRIETAIRE)
    assert {close, ouverte} == {c["id"] for c in claire.get("/acces/mes-commandes").json()}
    with scene.session() as s:
        supprimer_compte(s, compte)
        s.commit()
        assert [c.id for c in s.exec(select(CommandeAcces)).all()] == [d_un_autre]


@pytest.mark.parametrize(("prenom", "nom"), [("Test", "Bernard"), ("Hugo", "Morel")])
def test_un_autre_compte_mis_sur_son_bail_ne_recoit_pas_ses_demandes(scene, prenom, nom):
    """Un bail peut passer à qui la demande ne nomme pas, un proche du même nom compris : elle garde
    son nom, et ce compte ne la lit ni ne l'emporte."""
    bail = louer_sans_compte(scene)
    demande = saisir(scene, f"bail-{bail}", scene.logement)["id"]
    client, compte = _inscrire(scene, bail, prenom, nom)
    assert client.get("/acces/mes-commandes").json() == []
    [lue] = scene.conseil.get("/acces/demandes").json()
    assert (lue["demandeur_nom"], lue["sans_compte"]) == (LOCATAIRE, True)
    with scene.session() as s:
        supprimer_compte(s, compte)
        s.commit()
        gardee = s.get(CommandeAcces, demande)
        assert (gardee.user_id, gardee.demandeur_nom) == (None, LOCATAIRE)


@pytest.mark.parametrize("nom", [None, LOCATAIRE])
def test_la_base_exige_un_compte_ou_un_nom_jamais_les_deux(scene, nom):
    with scene.session() as s:
        s.add(
            CommandeAcces(
                user_id=scene.proprio_id if nom else None,
                demandeur_nom=nom,
                lot_id=scene.logement,
                type="vigik",
            )
        )
        with pytest.raises(IntegrityError, match="ck_commande_acces_demandeur"):
            s.commit()


def test_les_apps_publiees_ne_recoivent_que_les_demandes_d_un_compte(scene):
    """Leur contrat exige `user_id` : une demande sans compte y ferait échouer toute la liste."""
    lot = posseder_sans_compte(scene)
    saisir(scene, f"fichier-{lot}", lot)
    avec_compte = scene.demander()["id"]
    file, apps = (scene.conseil.get(u) for u in ("/acces/demandes", "/admin/commandes-acces"))
    assert (file.status_code, apps.status_code) == (200, 200)
    assert len(file.json()) == 2
    assert [c["id"] for c in apps.json()] == [avec_compte]


@pytest.mark.parametrize("action", ["accepter", "refuser"])
def test_les_apps_ne_reglent_pas_d_un_geste_une_demande_qu_elles_ne_montrent_pas(scene, action):
    lot = posseder_sans_compte(scene)
    demande = saisir(scene, f"fichier-{lot}", lot)["id"]
    avant = _notifications(scene)
    r = scene.conseil.post(f"/admin/commandes-acces/{demande}/traiter", json={"action": action})
    assert r.status_code == 409 and "sur le site" in r.json()["detail"], r.text
    with scene.session() as s:
        assert s.get(CommandeAcces, demande).statut == StatutCommande.en_attente
    assert (scene.courriels, _notifications(scene)) == ([], avant)


# ── Un an après ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("close", [True, False])
def test_un_an_apres_la_demande_part_avec_le_nom_qu_elle_porte(scene, close):
    regler(scene)
    lot = posseder_sans_compte(scene)
    demande = saisir(scene, f"fichier-{lot}", lot)["id"]
    gardee = scene.demander()["id"]
    if close:
        scene.geste(demande, "refus")

    def purge(jours: int) -> set:
        with scene.session() as s:
            #  Les clés de la production : c'est la base qui emporte les étapes de la demande.
            s.connection().exec_driver_sql("SET LOCAL session_replication_role = 'origin'")
            purger(s, horloge.maintenant() + timedelta(days=jours))
            s.commit()
            return set(s.exec(select(CommandeAcces.id)).all())

    assert purge(364) == {demande, gardee}
    assert purge(366) == {gardee}
    with scene.session() as s:
        etapes = select(EtapeDemandeAcces).where(EtapeDemandeAcces.commande_id == demande)
        assert s.exec(etapes).all() == []
