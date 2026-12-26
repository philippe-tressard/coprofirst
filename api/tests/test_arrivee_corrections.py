"""L'arrivée déclarée dans l'ordre où la vie la bouscule (#4130) : un bail déjà là, une vente
annulée, un profil qui change, une société corrigée. Ce qui s'efface, et quand :
`test_arrivee_declaree.py` ; qui lit quoi : `test_arrivee_routes.py`."""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlmodel import func, select

from app.models.arrivees import ArriveeBien, ArriveeDeclaree
from app.models.core import (
    LocationBail,
    LotImport,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    UserLot,
)
from app.utils import arrivee_declaree as arrivee
from app.utils import horloge
from app.utils.arrivee_societe import confirmer, proposer
from app.utils.roles_du_statut import changer_statut
from app.utils.societe_du_compte import changer_societe
from app.utils.vente_annulation import annuler
from tests.aides_arrivee import ACHAT, ENTIERE, TRAITEE, declarer, lot_seul, reste
from tests.aides_base import session_fk_fixture  # noqa: F401
from tests.aides_horloge import il_y_a_jours
from tests.aides_location import rattacher_au_lot
from tests.aides_vente import BAILLEUR, LOCATAIRE, RESIDENT, compte_de, vendre

pytestmark = pytest.mark.usefixtures("heure_hostile")

BAIL = {"emmenage": True, "date_arrivee": "2026-12-01", "biens": [{"nature": "logement"}]}


# ── Deux ans, et le nom de l'interphone ───────────────────────────────────────


@pytest.mark.parametrize("traitee", [False, True])
def test_le_conseil_ne_repousse_pas_les_deux_ans(session, traitee):
    compte = compte_de(session, "Nouveau")
    ligne = declarer(session, compte, **ACHAT)
    ligne.donnee_le = donnee = il_y_a_jours(700)
    if traitee:
        for bien in arrivee.biens_de(session, ligne):
            arrivee.traiter(session, ligne, bien.id)
    session.add(ligne)
    session.commit()
    assert reste(session, compte)["traitee"] is traitee
    declarer(session, compte, par_le_conseil=True, **{**ACHAT, "achat_a_plusieurs": False})
    assert arrivee.arrivee_de(session, compte.id).donnee_le == donnee
    assert reste(session, compte)["traitee"] is False


def test_reenregistrer_les_memes_oui_ne_rouvre_pas_une_declaration_traitee(session):
    compte = compte_de(session, "Nouveau")
    ligne = declarer(session, compte, **ACHAT)
    for bien in arrivee.biens_de(session, ligne):
        arrivee.traiter(session, ligne, bien.id)
    session.commit()
    declarer(session, compte, achat=True)
    assert reste(session, compte) == TRAITEE


def test_la_demarche_envoyee_le_nom_de_l_interphone_ne_se_garde_plus(session):
    compte = compte_de(session, "Durand", LOCATAIRE, demarche_arrivant=arrivee.DEMARCHE_ENVOYEE)
    declarer(session, compte, emmenage=True, nom_interphone="Durand Martin")
    assert arrivee.arrivee_de(session, compte.id).nom_interphone is None


def test_un_envoi_vide_efface_tout(session):
    compte = compte_de(session, "Nouveau")
    declarer(session, compte, **ACHAT)
    declarer(session, compte)
    assert reste(session, compte) is None
    assert session.exec(select(func.count(ArriveeBien.id))).one() == 0


def test_la_base_efface_seule_pour_l_image_d_avant(session_fk):
    """L'image précédente ne connaît pas ces tables : supprimer un compte doit y passer."""
    compte = compte_de(session_fk, "Durand")
    declarer(session_fk, compte, **ACHAT)
    session_fk.execute(text("delete from utilisateur where id = :id"), {"id": compte.id})
    session_fk.commit()
    for table in (ArriveeDeclaree, ArriveeBien):
        assert session_fk.exec(select(func.count(table.id))).one() == 0


# ── Le bail ou la vente d'abord, ou défait ensuite ────────────────────────────


def _bail(session, compte, lot, **champs) -> LocationBail:
    bail = LocationBail(lot_id=lot.id, locataire_id=compte.id, **champs)
    session.add(bail)
    session.commit()
    return bail


def test_le_bail_etait_la_avant_la_reponse_rien_a_refaire(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    _bail(session, compte, lot_seul(session, "12"), date_entree="2026-12-01")
    declarer(session, compte, **BAIL)
    assert reste(session, compte) == TRAITEE


def test_un_bail_d_une_autre_date_ne_regle_que_le_lot_nomme(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    _bail(session, compte, lot_seul(session, "12"), date_entree="2020-01-01")
    declarer(session, compte, **BAIL)
    assert reste(session, compte)["traitee"] is False
    declarer(session, compte, **{**BAIL, "biens": [{"nature": "logement", "numero": "12"}]})
    assert reste(session, compte) == TRAITEE


def test_le_bail_supprime_redevient_a_faire(session):
    compte = compte_de(session, "Durand", LOCATAIRE)
    declarer(session, compte, **{**BAIL, "biens": [{"nature": "logement"}, {"nature": "cave"}]})
    bail = _bail(session, compte, lot_seul(session, "12"))
    ligne = arrivee.arrivee_de(session, compte.id)
    assert [b.traite_le is not None for b in arrivee.biens_de(session, ligne)] == [True, False]
    session.delete(bail)
    session.commit()
    assert not any(b.traite_le for b in arrivee.biens_de(session, ligne))


@pytest.mark.parametrize("les_deux", [False, True])
def test_la_vente_annulee_redevient_a_faire(session, les_deux):
    acheteur, vendeur = compte_de(session, "Nouveau"), compte_de(session, "Ancien", BAILLEUR)
    lot = lot_seul(session, "12")
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    biens = ACHAT["biens"] if les_deux else ACHAT["biens"][:1]
    declarer(session, acheteur, **{**ACHAT, "biens": biens})
    vente = vendre(session, [lot], [vendeur], [acheteur])
    assert reste(session, acheteur)["traitee"] is not les_deux
    annuler(session, vente, vendeur)
    session.commit()
    ligne = arrivee.arrivee_de(session, acheteur.id)
    assert ligne.traitee_le is None
    assert not any(b.traite_le for b in arrivee.biens_de(session, ligne))
    #  La vente refaite règle de nouveau son bien, et lui seul.
    vendre(session, [lot], [vendeur], [acheteur])
    assert reste(session, acheteur)["traitee"] is not les_deux


# ── Le profil change ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "avant, apres, garde",
    [
        (RESIDENT, BAILLEUR, {"achat", "date_arrivee", "ancien_coproprietaire"}),
        (RESIDENT, LOCATAIRE, {"emmenage", "nom_interphone"}),
        (LOCATAIRE, RESIDENT, {"emmenage", "nom_interphone"}),
        (LOCATAIRE, BAILLEUR, None),
        (RESIDENT, StatutUtilisateur.syndic, None),
    ],
)
def test_un_profil_qui_change_ne_garde_que_ses_reponses(session, avant, apres, garde):
    """Une date de bail relue comme une date d'achat préremplirait une vente fausse."""
    compte = compte_de(session, "Durand", avant)
    declarer(session, compte, **ACHAT, emmenage=True, nom_interphone="Durand Martin")
    changer_statut(compte, apres, acteur_id=compte.id)
    session.commit()
    ligne = arrivee.arrivee_de(session, compte.id)
    if garde is None:
        assert ligne is None
        assert session.exec(select(func.count(ArriveeBien.id))).one() == 0
        return
    champs = ("emmenage", "achat", "date_arrivee", "ancien_coproprietaire", "nom_interphone")
    assert {c for c in champs if getattr(ligne, c) is not None} == garde
    assert bool(arrivee.biens_de(session, ligne)) is ("achat" in garde)


def test_un_compte_modifie_sans_changer_de_profil_garde_ses_reponses(session):
    compte = compte_de(session, "Nouveau")
    declarer(session, compte, **ACHAT)
    compte.telephone = "0102030405"
    session.add(compte)
    session.commit()
    assert reste(session, compte) == ENTIERE


# ── La société ────────────────────────────────────────────────────────────────


def _ligne(session, nom, numero="50", **champs) -> LotImport:
    ligne = LotImport(numero=numero, type_raw="Parking", nom_coproprietaire=nom, **champs)
    session.add(ligne)
    session.commit()
    return ligne


@pytest.fixture()
def gerant(session):
    return compte_de(session, "Durand", BAILLEUR, prenom="Zoé", societe="SCI Martin")


def test_la_societe_qui_tient_un_lot_se_corrige_sans_se_vider(session, gerant):
    ligne = _ligne(session, "SCI MARTIN")
    confirmer(session, gerant, [ligne.id])
    session.commit()
    with pytest.raises(HTTPException) as refus:
        changer_societe(session, gerant, " ")
    assert refus.value.status_code == 409 and gerant.societe == "SCI Martin"
    with pytest.raises(HTTPException):
        changer_societe(session, gerant, " - ")
    changer_societe(session, gerant, "SCI Martin et fils")
    assert gerant.societe == "SCI Martin et fils"


def test_la_societe_qui_ne_tient_rien_se_vide(session, gerant):
    confirmer(session, gerant, [])
    ligne = _ligne(session, "DURAND ZOE")
    ligne.lot_id = lot_seul(session, "50").id
    session.add_all([ligne, UserLot(user_id=gerant.id, lot_id=ligne.lot_id)])
    session.commit()
    #  Une ligne écartée ne compte pas, ni celle qui nomme aussi un autre copropriétaire du lot.
    autre = compte_de(session, "Petit", prenom="Luc")
    a_deux = _ligne(session, "SCI MARTIN ; PETIT LUC", "51", lot_id=lot_seul(session, "51").id)
    _ligne(session, "SCI MARTIN", lot_id=ligne.lot_id, statut=StatutLotImport.ignore)
    session.add_all([UserLot(user_id=c.id, lot_id=a_deux.lot_id) for c in (gerant, autre)])
    session.commit()
    changer_societe(session, gerant, "")
    assert gerant.societe is None


def test_un_syndic_ne_vide_pas_sa_societe(session):
    compte = compte_de(session, "Durand", StatutUtilisateur.syndic, societe="Cabinet")
    with pytest.raises(HTTPException) as refus:
        changer_societe(session, compte, "")
    assert refus.value.status_code == 400


@pytest.mark.parametrize("societe", ["-", " - ", "株式会社"])
def test_la_meme_societe_renvoyee_ne_change_rien(session, societe):
    """Le profil renvoie toujours la société, même pour changer le seul téléphone."""
    compte = compte_de(session, "Durand", StatutUtilisateur.syndic, societe=societe)
    changer_societe(session, compte, societe)
    assert compte.societe == societe


def test_une_societe_en_lettres_non_latines_s_enregistre(session):
    compte = compte_de(session, "Durand", BAILLEUR, societe="Cabinet")
    changer_societe(session, compte, "株式会社")
    assert compte.societe == "株式会社"


def test_confirmer_se_rejoue(session, gerant):
    """La validation du compte a pu rattacher l'une des lignes par le nom, entre-temps."""
    premiere, seconde = _ligne(session, "SCI MARTIN"), _ligne(session, "SCI MARTIN", "51")
    confirmer(session, gerant, [premiere.id])
    session.commit()
    confirmer(session, gerant, [premiere.id, seconde.id])
    session.commit()
    assert session.exec(select(func.count(UserLot.id))).one() == 2
    with pytest.raises(HTTPException) as refus:
        confirmer(session, gerant, [_ligne(session, "SCI AUTRE", "52").id])
    assert refus.value.status_code == 409


@pytest.mark.parametrize(
    "etat, rendu",
    [
        (StatutLotImport.lot_lie, StatutLotImport.lot_lie),
        (StatutLotImport.resolu, StatutLotImport.resolu),
    ],
)
def test_confirmer_ne_rattache_que_le_compte_confirme(session, gerant, etat, rendu):
    """🔴 Le conseil confirme UN compte : qui d'autre figure sur la ligne ne reçoit rien, et un
    locataire parti ne retrouve pas son lien éteint."""
    lot = lot_seul(session, "50")
    attend = compte_de(session, "Petit", prenom="Luc")
    parti = compte_de(session, "Martin", LOCATAIRE)
    session.add(UserLot(user_id=parti.id, lot_id=lot.id, type_lien=TypeLien.locataire, actif=False))
    sur_la_ligne = [
        {"user_id": attend.id, "type_lien": "propriétaire"},
        {"user_id": parti.id, "type_lien": "locataire"},
        {"user_id": 9999, "type_lien": "propriétaire"},
    ]
    ligne = _ligne(
        session,
        "SCI MARTIN",
        statut=etat,
        lot_id=lot.id,
        utilisateurs_json=json.dumps(sur_la_ligne),
    )
    confirmer(session, gerant, [ligne.id])
    session.commit()
    actifs = select(UserLot.user_id).where(UserLot.actif)
    assert session.exec(actifs).all() == [gerant.id]
    #  Qui attend encore garde sa ligne ouverte : l'appariement le jugera, avec ses gardes.
    assert session.get(LotImport, ligne.id).statut == rendu
    assert proposer(session, gerant) == []
    #  Et la société dont ce lot dépend ne se vide pas pour autant.
    session.get(LotImport, ligne.id).importe_le = horloge.maintenant()
    session.commit()
    with pytest.raises(HTTPException):
        changer_societe(session, gerant, "")


def test_confirmer_donne_au_bail_son_bailleur(session, gerant):
    lot = lot_seul(session, "50")
    bail = _bail(session, compte_de(session, "Martin", LOCATAIRE), lot)
    ligne = _ligne(session, "SCI MARTIN", lot_id=lot.id)
    confirmer(session, gerant, [ligne.id])
    session.commit()
    session.refresh(bail)
    assert bail.bailleur_id == gerant.id


@pytest.mark.parametrize("societe", ["SCI", "sci", "S.C.I.", "Société civile immobilière", "SARL"])
def test_une_forme_juridique_seule_ne_propose_rien(session, gerant, societe):
    _ligne(session, "SCI MARTIN")
    gerant.societe = societe
    session.commit()
    assert proposer(session, gerant) == []
