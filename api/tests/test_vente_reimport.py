"""Une ligne importée AVANT la vente ne rend au vendeur ni le lot, ni son badge (#4129)."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from app.models.acces import Telecommande, TelecommandeImport
from app.models.core import LotImport, StatutLotImport, StatutUtilisateur, TypeLien
from app.routers.acces.resident import _declarer_acces
from app.routers.acces.socle_imports import PatchImportBody, patch
from app.utils import horloge
from app.utils.purge_ventes import effacer_les_ventes_echues
from app.utils.rattachement_locataire import lier_locataire
from app.utils.resolution_acces import rattacher
from app.utils.resolution_lots import resoudre_imports
from app.utils.types_acces import TYPES_ACCES
from tests.aides_base import compte
from tests.aides_location import lot_neuf, rattacher_au_lot
from tests.aides_vente import liens_du_lot, vendre


@pytest.fixture()
def vendu(session):
    lot = lot_neuf(session, "12")
    vendeur = compte(session, nom="Ancien", prenom="Luc")
    acheteur = compte(session, nom="Nouveau", prenom="Zoé")
    for personne in (vendeur, acheteur):
        personne.statut = StatutUtilisateur.copropriétaire_résident
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    return lot, vendeur, acheteur


def test_la_ligne_du_lot_ne_ranime_pas_le_lien_du_vendeur(session, vendu):
    lot, vendeur, acheteur = vendu
    session.add(
        LotImport(
            numero=lot.numero,
            type_raw="T3",
            etage_raw="2",
            no_coproprietaire="N12",
            nom_coproprietaire="ANCIEN Luc",
            lot_id=lot.id,
            statut=StatutLotImport.utilisateur_lie,
            utilisateurs_json=json.dumps([{"user_id": vendeur.id, "type_lien": "propriétaire"}]),
        )
    )
    session.commit()
    vendre(session, [lot], [vendeur], [acheteur])
    assert resoudre_imports(session)["resolus"] == 1
    session.commit()
    session.expire_all()
    actifs = {lien.user_id for lien in lot.user_lots if lien.actif}
    assert actifs == {acheteur.id}


def _ligne_de_badge(session, lot, vendeur) -> TelecommandeImport:
    ligne = TelecommandeImport(
        nom_proprietaire="ANCIEN Luc",
        reference="T-77",
        lot_id=lot.id,
        user_proprietaire_id=vendeur.id,
    )
    session.add(ligne)
    session.commit()
    return ligne


@pytest.mark.parametrize(("devenir", "garde"), [("parti", False), ("locataire", True)])
def test_un_badge_encore_a_rattacher_n_est_pas_mis_en_main_du_vendeur(
    session, vendu, devenir, garde
):
    lot, vendeur, acheteur = vendu
    ligne = _ligne_de_badge(session, lot, vendeur)
    vendre(
        session,
        [lot],
        [vendeur],
        [acheteur],
        devenirs=[{"compte_id": vendeur.id, "devenir": devenir}],
    )
    objet = rattacher(TYPES_ACCES["telecommande"], ligne, session)
    assert (objet.lot_id, objet.user_id) == (lot.id, vendeur.id if garde else None)


def test_corriger_la_ligne_apres_la_vente_ne_rend_pas_le_badge_au_vendeur(session, vendu):
    lot, vendeur, acheteur = vendu
    type_acces = TYPES_ACCES["telecommande"]
    ligne = _ligne_de_badge(session, lot, vendeur)
    objet = rattacher(type_acces, ligne, session)
    session.commit()
    assert objet.user_id == vendeur.id
    vendre(session, [lot], [vendeur], [acheteur])
    patch(type_acces, ligne.id, PatchImportBody(notes_admin="vu avec le syndic"), session)
    session.expire_all()
    assert objet.user_id is None


def test_l_acheteur_qui_declare_le_badge_en_devient_le_porteur(session, vendu):
    lot, vendeur, acheteur = vendu
    ligne = _ligne_de_badge(session, lot, vendeur)
    vendre(session, [lot], [vendeur], [acheteur])
    session.refresh(acheteur)
    declare = _declarer_acces(session, TYPES_ACCES["telecommande"], "T-77", acheteur)
    assert declare.import_resolu
    assert session.get(Telecommande, declare.id).user_id == acheteur.id
    assert ligne.user_proprietaire_id == acheteur.id


@pytest.mark.parametrize("ans", [0, 2])
def test_corriger_la_ligne_laisse_le_badge_a_l_acheteur_qui_l_a_en_main(session, vendu, ans):
    """Deux ans après, la vente ne sait plus qui a vendu : le lien éteint du vendeur le dit."""
    lot, vendeur, acheteur = vendu
    ligne = _ligne_de_badge(session, lot, vendeur)
    badge = rattacher(TYPES_ACCES["telecommande"], ligne, session)
    session.commit()
    assert badge.user_id == vendeur.id
    vendre(session, [lot], [vendeur], [acheteur])
    badge.user_id = acheteur.id
    session.add(badge)
    session.commit()
    if ans:
        effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=ans * 365))
    patch(TYPES_ACCES["telecommande"], ligne.id, PatchImportBody(notes_admin="x"), session)
    session.expire_all()
    assert badge.user_id == acheteur.id


@pytest.mark.parametrize("correction", ["autre lot", "repris au locataire"])
def test_la_ligne_corrigee_ne_laisse_pas_le_badge_a_qui_ne_l_a_plus(session, vendu, correction):
    """Déplacé vers le lot vendu, il n'est pas au voisin ; repris au locataire, pas au locataire."""
    lot, vendeur, acheteur = vendu
    ligne = _ligne_de_badge(session, lot, vendeur)
    autre = compte(session, nom="Voisin", prenom="Ève")
    avant = lot_neuf(session, "5") if correction == "autre lot" else lot
    ligne.lot_id = avant.id
    if correction == "autre lot":
        ligne.user_proprietaire_id = autre.id
    else:
        ligne.user_locataire_id, ligne.chez_locataire = autre.id, True
    badge = rattacher(TYPES_ACCES["telecommande"], ligne, session)
    badge.user_id = autre.id
    session.commit()
    vendre(session, [lot], [vendeur], [acheteur])
    badge.user_id = autre.id
    session.add(badge)
    session.commit()
    corps = (
        PatchImportBody(lot_id=lot.id, user_proprietaire_id=vendeur.id)
        if correction == "autre lot"
        else PatchImportBody(chez_locataire=False)
    )
    patch(TYPES_ACCES["telecommande"], ligne.id, corps, session)
    session.expire_all()
    assert (badge.lot_id, badge.user_id) == (lot.id, None)


def test_le_vendeur_revenu_comme_locataire_retrouve_un_lien(session, vendu):
    lot, vendeur, acheteur = vendu
    vendre(session, [lot], [vendeur], [acheteur])
    lier_locataire(session, vendeur.id, [lot])
    session.commit()
    assert liens_du_lot(session, lot) == {
        (vendeur.id, "locataire", True),
        (acheteur.id, "propriétaire", True),
    }
