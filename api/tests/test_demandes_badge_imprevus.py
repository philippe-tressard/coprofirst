"""Ce qui change PENDANT qu'une demande de badge se traite (#4370) : une vente, un départ, une app
publiée, un autre membre du conseil, un envoi qui casse.

Le parcours dure des jours : la demande reste ouverte après que le badge est posé. Chaque test
ci-dessous est un geste écrit avant le parcours, qui prenait « ouverte » pour « rien n'est fait ».
"""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlmodel import select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot
from app.models.core import RoleUtilisateur, StatutAcces, TypeLien, UserLot, Utilisateur
from app.models.demandes_acces import EtapeDemandeAcces, StockAcces
from app.models.gouvernance import MembreSyndic
from app.models.validations import CommandeAcces
from app.utils import horloge
from app.utils.demandes_acces import envoi, etapes, gestes, stock
from app.utils.demandes_acces.conservation import purger
from app.utils.demandes_acces.facturation import payeur
from app.utils.email import send_email as envoi_reel
from app.utils.preferences_mail import trier_destinataires
from app.utils.suppression_compte import supprimer_compte
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_demandes_acces import SYNDIC, louer, regler, scene_fixture  # noqa: F401 — fixture
from tests.aides_http import client_http, moteur_et_batiments_fixture  # noqa: F401 — `moteur`
from tests.aides_location import rattacher_au_lot
from tests.aides_vente import compte_de, vendre


def _posee(scene, demande: int, code: str = "V-9") -> None:
    """Le badge est choisi, puis affecté au lot et au demandeur."""
    scene.geste(demande, "codes", codes=[code])
    scene.geste(demande, "affectation")


def _remise_et_facture(scene, demande: int, montant: int = 1200) -> dict:
    scene.geste(demande, "site")
    scene.geste(
        demande, "remise", remis_par_id=scene.conseil_id, le="2026-12-30", lieu="bal_demandeur"
    )
    scene.geste(demande, "facturation", montant_centimes=montant)
    ((_, facture),) = scene.recus("badge_facturation_syndic")
    return facture


def _vendre_le_logement(scene, **champs) -> None:
    with scene.session() as s:
        acheteur = compte_de(s, "Nouveau")
        lot, vendeur = s.get(Lot, scene.logement), s.get(Utilisateur, scene.proprio_id)
        vendre(s, [lot], [vendeur], [acheteur], **champs)


def _partir(scene) -> None:
    """Le locataire quitte le logement : bail terminé, lien éteint."""
    with scene.session() as s:
        for bail in s.exec(select(LocationBail)).all():
            bail.statut, bail.date_sortie_reelle = StatutBail.termine, horloge.aujourd_hui()
            s.add(bail)
        for lien in s.exec(select(UserLot).where(UserLot.user_id == scene.locataire_id)).all():
            lien.actif = False
            s.add(lien)
        s.commit()


# ── La vente ─────────────────────────────────────────────────────────────────


def test_une_vente_ne_refuse_que_les_demandes_sans_badge_pose(scene):
    regler(scene)
    servie, attend = scene.demander()["id"], scene.demander()["id"]
    _posee(scene, servie)
    _vendre_le_logement(scene)
    assert scene.lire(attend)["statut"] == "refusee"
    assert (scene.lire(servie)["statut"], scene.lire(servie)["etape"]) == ("en_attente", "site")
    #  Le badge a été demandé, posé et remis du temps du vendeur : c'est lui que le syndic facture.
    facture = _remise_et_facture(scene, servie)
    assert re.search("martin", facture["proprietaire"], re.I)
    assert not re.search("nouveau", facture["proprietaire"], re.I)


def _supprimer(scene, modele, du_locataire) -> None:
    with scene.session() as s:
        s.delete(s.exec(select(modele).where(du_locataire == scene.locataire_id)).one())
        s.commit()


#: Acheteur choisi, son bail en cours : la vente elle-même le refuse (`ACHETEUR_LOCATAIRE`).
@pytest.mark.parametrize(
    ("parti", "loue_par", "par_son_nom"),
    [
        (False, UserLot, False),
        (True, UserLot, False),
        (True, LocationBail, False),
        (False, UserLot, True),
        (True, UserLot, True),
        (False, LocationBail, True),
        (True, LocationBail, True),
    ],
)
def test_le_locataire_qui_achete_le_lot_ne_paie_pas_le_badge_demande_en_locataire(
    scene, parti, loue_par, par_son_nom
):
    """Locataire par son seul bail ou son seul lien au lot, acheteur choisi ou noté par son nom."""
    regler(scene)
    louer(scene)
    if loue_par is UserLot:
        _supprimer(scene, LocationBail, LocationBail.locataire_id)
    demande = scene.demander(scene.locataire)["id"]
    _posee(scene, demande)
    if loue_par is LocationBail:
        _supprimer(scene, UserLot, UserLot.user_id)
    if parti:
        _partir(scene)
    with scene.session() as s:
        lot = s.get(Lot, scene.logement)
        vendeur, acheteur = (s.get(Utilisateur, i) for i in (scene.proprio_id, scene.locataire_id))
        if par_son_nom:
            vendre(s, [lot], [vendeur], [(acheteur.nom, acheteur.prenom)])
            rattacher_au_lot(s, acheteur, lot, TypeLien.propriétaire)
        else:
            vendre(s, [lot], [vendeur], [acheteur])
        assert payeur(s, s.get(CommandeAcces, demande)).nom == "Test MARTIN"


def test_un_badge_sans_lot_repris_au_vendeur_n_est_pas_en_reserve(scene):
    regler(scene)
    errant = scene.badge(TELECOMMANDE, "TC-1", a=scene.proprio_id)
    reponse = {"type_acces": "telecommande", "objet_id": errant, "rendu": True}
    _vendre_le_logement(scene, badges=[reponse])
    _hors_du_stock(scene, errant)


def test_un_badge_sans_lot_d_un_compte_supprime_n_est_pas_en_reserve(scene):
    regler(scene)
    errant = scene.badge(TELECOMMANDE, "TC-1", a=scene.locataire_id)
    pose = scene.badge(TELECOMMANDE, "TC-2", lot=scene.place, a=scene.locataire_id)
    with scene.session() as s:
        supprimer_compte(s, scene.locataire_id)
        s.commit()
    _hors_du_stock(scene, errant)
    with scene.session() as s:
        assert s.get(TELECOMMANDE.modele, pose).statut == StatutAcces.actif  # il reste au lot


def _hors_du_stock(scene, ident: int) -> None:
    with scene.session() as s:
        objet = s.get(TELECOMMANDE.modele, ident)
        assert (objet.user_id, objet.statut) == (None, StatutAcces.suspendu)
    assert scene.stock()[("telecommande", None)]["nombre"] == 0
    lue = scene.conseil.get("/acces/admin/telecommandes").json()
    assert [li["porteur_nom"] for li in lue if li["id"] == ident] == ["—"]  # pas « En stock »


# ── Le locataire qui part ────────────────────────────────────────────────────


def test_un_demandeur_parti_ne_recoit_plus_de_badge(scene):
    regler(scene)
    louer(scene)
    demande, choisie = (scene.demander(scene.locataire)["id"] for _ in range(2))
    scene.geste(choisie, "codes", codes=["V-9"])
    _partir(scene)
    scene.geste(demande, "codes", 409, codes=["V-10"])
    scene.geste(choisie, "affectation", 409)
    assert scene.geste(choisie, "refus", motif="Parti")["statut"] == "refusee"


def test_parti_apres_l_affectation_c_est_encore_son_bailleur_qui_paie(scene):
    regler(scene)
    louer(scene)
    demande = scene.demander(scene.locataire)["id"]
    _posee(scene, demande)
    _partir(scene)
    lue = scene.lire(demande)
    assert lue["locataire"] is True and re.search("martin", lue["proprietaire_nom"], re.I)
    facture = _remise_et_facture(scene, demande)
    assert re.search("bernard", facture["locataire"], re.I)
    #  Le locataire n'apprend pas qu'il paiera, et son bailleur reçoit le sien.
    assert len(scene.recus("badge_recap")) == 2
    assert all(ctx["bailleur"] or ctx["locataire"] for _, ctx in scene.recus("badge_recap"))


# ── Le ✓ des apps publiées ───────────────────────────────────────────────────


def _cocher(scene, demande: int, *codes: str):
    corps = {"action": "accepter", "codes": list(codes)}
    return scene.conseil.post(f"/admin/commandes-acces/{demande}/traiter", json=corps)


def test_un_parcours_commence_ne_s_accepte_pas_d_un_geste(scene):
    regler(scene)
    demande = scene.demander()["id"]
    _posee(scene, demande)
    r = _cocher(scene, demande, "V-SECOND")
    assert r.status_code == 409 and "sur le site" in r.text
    assert scene.lire(demande)["etape"] == "site"
    assert "V-SECOND" not in scene.conseil.get("/acces/admin/vigiks").text


def test_un_code_choisi_pour_un_autre_ne_s_accepte_pas(scene):
    regler(scene)
    scene.badge(VIGIK, "V-1", batiment=scene.batiment)
    choisie, autre = scene.demander()["id"], scene.demander()["id"]
    scene.geste(choisie, "codes", codes=["V-1"])
    assert _cocher(scene, autre, "V-1").status_code == 409
    assert _cocher(scene, autre, "V-2").status_code == 200


# ── Deux badges perdus ───────────────────────────────────────────────────────


def test_deux_badges_perdus_se_desactivent_ensemble(scene):
    regler(scene)
    premier, second, troisieme = (
        scene.badge(VIGIK, code, lot=scene.logement) for code in ("V-1", "V-2", "V-3")
    )
    demande = scene.demander(raison="perte", quantite=2)["id"]
    trop = [premier, second, troisieme]
    scene.geste(demande, "ancien", 422, objet_ids=trop, desactive=True)
    suite = scene.geste(demande, "ancien", objet_ids=[premier, second], desactive=True)
    assert [b["code"] for b in suite["anciens"]] == ["V-1", "V-2"]
    with scene.session() as s:
        statuts = [s.get(VIGIK.modele, i).statut.value for i in trop]
    assert statuts == ["perdu", "perdu", "actif"]


# ── Deux gestes au même instant ──────────────────────────────────────────────


def _attend(session) -> None:
    """Un verrou tenu par l'autre geste se voit : on ne l'attend que deux dixièmes."""
    session.exec(text("SET LOCAL lock_timeout = '200ms'"))


def test_deux_demandes_ne_prennent_pas_le_meme_badge(scene):
    regler(scene)
    scene.badge(VIGIK, "V-1", batiment=scene.batiment)
    demandes = [scene.demander()["id"] for _ in range(2)]

    def prendre(s, ident: int) -> None:
        commande = s.get(CommandeAcces, ident)
        acteur = s.get(Utilisateur, scene.conseil_id)
        gestes.prendre(s, commande, etapes.verrouiller(s, commande), ["V-1"], acteur)

    with scene.session() as un, scene.session() as deux:
        prendre(un, demandes[0])
        _attend(deux)
        with pytest.raises(OperationalError):
            prendre(deux, demandes[1])
        deux.rollback()
        un.commit()
        with pytest.raises(HTTPException) as refus:
            prendre(deux, demandes[1])
        assert refus.value.status_code == 409


def test_l_alerte_se_decide_l_un_apres_l_autre(scene):
    regler(scene)
    scene.compter("V-1\nV-2\nV-3", batiment=scene.batiment)
    with scene.session() as un, scene.session() as deux:
        stock.apres_mouvement(un)
        _attend(deux)
        with pytest.raises(OperationalError):
            stock.apres_mouvement(deux)
        deux.rollback()
        un.commit()
        stock.apres_mouvement(deux)
        assert deux.exec(select(StockAcces)).all()


# ── L'envoi au syndic ────────────────────────────────────────────────────────


def _jusqu_a_la_facture(scene) -> int:
    demande = scene.demander()["id"]
    scene.jusqu_a_la_remise(demande, "V-9")
    return demande


def test_un_envoi_qui_casse_rouvre_la_demande(scene, monkeypatch):
    regler(scene)
    demande = _jusqu_a_la_facture(scene)

    async def _casse(*_, **__):
        raise RuntimeError("relais coupé")

    monkeypatch.setattr("app.utils.email.send_email", _casse)
    with pytest.raises(RuntimeError):
        scene.geste(demande, "facturation", montant_centimes=1200)
    lue = scene.lire(demande)
    assert (lue["statut"], lue["etape"]) == ("en_attente", "facturation")


def test_le_syndic_recoit_meme_s_il_a_coupe_ses_courriels(scene, monkeypatch):
    """Son compte a coupé les courriels de la résidence : la facturation s'adresse à son mandat
    (#2006). Elle rendait 502, sans issue."""
    regler(scene)
    with scene.session() as s:
        gestionnaire = compte_de(s, "Lambert", preferences_notifications="{}")
        membre = s.exec(select(MembreSyndic)).one()
        membre.user_id = gestionnaire.id
        s.add(membre)
        s.commit()
    demande = _jusqu_a_la_facture(scene)
    partis: list[tuple[str, list[str]]] = []

    async def _transport(code, _contexte, _session, *, to, **_) -> bool:
        partis.append((code, to))
        return True

    monkeypatch.setattr("app.utils.email.send_email", envoi_reel)
    monkeypatch.setattr("app.utils.email._envoyer_modele", _transport)
    monkeypatch.setattr("app.utils.preferences_mail.mail_autorise", lambda *_: False)
    monkeypatch.setattr("app.utils.email.mail_autorise", lambda *_: False)
    with scene.session() as s:  # l'aperçu trie comme l'envoi
        assert trier_destinataires(s, envoi.destinataires(s)) == ([SYNDIC], [])
    assert scene.geste(demande, "facturation", montant_centimes=1200)["statut"] == "acceptee"
    assert scene.conseil.post("/acces/stock/envoi").status_code == 200
    au_syndic = [code for code, to in partis if to == [SYNDIC]]
    assert au_syndic == ["badge_facturation_syndic", "badge_stock_syndic"]


# ── Ce que l'écran dit ───────────────────────────────────────────────────────


def test_une_demande_jamais_close_ne_garde_pas_ses_textes_sans_fin(scene):
    """Remise, jamais facturée : sans fin, rien ne s'effaçait. Le nom compte de la remise ; les
    commentaires, du dernier geste — celui qu'on vient d'écrire ne part pas la nuit d'après.
    Remise le jour même : à une date posée, l'an passait avant la purge d'essai (#4462)."""
    le = horloge.aujourd_hui().isoformat()
    regler(scene)
    demande = scene.demander(motif="Le soir.")["id"]
    _posee(scene, demande)
    scene.geste(demande, "site")
    scene.geste(demande, "remise", remis_par_nom="Le gardien", le=le, lieu="main_propre")
    r = scene.conseil.put(
        f"/acces/demandes/{demande}/commentaire", json={"commentaire": "Relancé."}
    )
    assert r.status_code == 200, r.text

    def purge(jours: int) -> tuple:
        with scene.session() as s:
            s.get(CommandeAcces, demande).mouvement_le = horloge.maintenant() + timedelta(days=100)
            s.commit()
            purger(s, horloge.maintenant() + timedelta(days=jours))
            s.commit()
            c = s.get(CommandeAcces, demande)
            assert c.traite_le is None
            return c.remis_par_nom, c.motif, c.commentaire_cs

    assert purge(364) == ("Le gardien", "Le soir.", "Relancé.")
    assert purge(400) == (None, "Le soir.", "Relancé.")
    assert purge(470) == (None, None, None)


def test_un_an_apres_la_remise_se_dit_sans_inventer_qui(scene):
    regler(scene)
    demande = scene.demander()["id"]
    _posee(scene, demande)
    scene.geste(demande, "site")
    scene.geste(demande, "remise", remis_par_nom="Le gardien", le="2026-12-30", lieu="main_propre")
    scene.geste(demande, "facturation", montant_centimes=1200)
    with scene.session() as s:
        assert purger(s, horloge.maintenant() + timedelta(days=400)) == 1
        s.commit()
    (suivie,) = scene.proprio.get("/acces/mes-commandes").json()
    assert suivie["remise"] == "En main propre le 30/12/2026."


@pytest.mark.parametrize(
    ("remettant", "reste"),
    [
        ({"remis_par_id": True}, ""),  # choisi dans la liste
        ({"remis_par_nom": "Mme DURAND Test"}, ""),  # tapé à la main
        ({"remis_par_nom": "M. Durand"}, ", par M. Durand"),  # peut-être un proche
        ({"remis_par_nom": "Le gardien"}, ", par Le gardien"),
    ],
)
def test_le_compte_qui_a_servi_un_autre_part_sans_laisser_son_nom(scene, moteur, remettant, reste):
    """Sa part dans la demande d'un AUTRE : l'étape garde sa date, plus personne ne la signe."""
    regler(scene)
    demande = scene.demander()["id"]
    _posee(scene, demande)
    scene.geste(demande, "site")
    if "remis_par_id" in remettant:
        remettant = {"remis_par_id": scene.conseil_id}
    scene.geste(demande, "remise", le="2026-12-30", lieu="main_propre", **remettant)
    scene.geste(demande, "facturation", montant_centimes=1200)
    with scene.session() as s:
        supprimer_compte(s, scene.conseil_id)
        s.commit()
    collegue, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, nom="Perrin")
    lue = collegue.get(f"/acces/demandes/{demande}").json()
    faites = [e for e in lue["etapes"] if e["fait_le"]]
    assert len(faites) == 5 and {e["fait_par"] for e in faites} == {None}
    assert lue["traite_par"] is None
    (suivie,) = scene.proprio.get("/acces/mes-commandes").json()
    assert suivie["remise"] == f"En main propre le 30/12/2026{reste}."


def test_un_type_de_badge_disparu_ne_casse_pas_l_ecran(scene):
    regler(scene)
    demande = scene.demander()["id"]
    with scene.session() as s:
        commande = s.get(CommandeAcces, demande)
        commande.type = "cle_magnetique"
        s.add(commande)
        s.commit()
    assert [d["id"] for d in scene.conseil.get("/acces/demandes").json()] == [demande]
    assert scene.conseil.get(f"/acces/demandes/{demande}").status_code == 409


def test_la_demande_d_un_lot_sans_batiment_se_compte(scene):
    regler(scene)
    scene.demander(lot=scene.place)
    ligne = scene.stock()[("vigik", None)]
    assert (ligne["sans_batiment"], ligne["nombre"], ligne["en_attente"]) == (True, 0, 1)


def test_un_code_perdu_ne_se_dit_pas_au_nom_de_en_stock(scene):
    regler(scene)
    scene.badge(TELECOMMANDE, "TC-1", statut=StatutAcces.perdu)
    lu = scene.compter("TC-1", type="telecommande", verifier=True)
    assert lu["entrees"][0]["ecartes"] == [
        {"code": "TC-1", "motif": "hors_service", "precision": "perdu"}
    ]


@pytest.mark.parametrize(
    ("modele", "colonne"), [(CommandeAcces, "remis_par_id"), (EtapeDemandeAcces, "fait_par_id")]
)
def test_la_base_delie_elle_meme_un_compte_supprime(modele, colonne):
    """L'image précédente ignore ces colonnes : revenue en service, elle ne saurait pas les vider."""
    (cle,) = modele.__table__.c[colonne].foreign_keys
    assert cle.ondelete == "SET NULL"
