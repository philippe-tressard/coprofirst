"""Une ligne importée AVANT la vente ne rend au vendeur ni le lot, ni son badge (#4129)."""

from __future__ import annotations

import json

import pytest

from app.models.acces import TelecommandeImport
from app.models.core import LotImport, StatutLotImport, StatutUtilisateur, TypeLien
from app.utils.resolution_acces import rattacher
from app.utils.resolution_lots import resoudre_imports
from app.utils.types_acces import TYPES_ACCES
from tests.aides_base import compte
from tests.aides_location import lot_neuf, rattacher_au_lot
from tests.aides_vente import vendre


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


@pytest.mark.parametrize(("devenir", "garde"), [("parti", False), ("locataire", True)])
def test_un_badge_encore_a_rattacher_n_est_pas_mis_en_main_du_vendeur(
    session, vendu, devenir, garde
):
    lot, vendeur, acheteur = vendu
    ligne = TelecommandeImport(
        nom_proprietaire="ANCIEN Luc",
        reference="T-77",
        lot_id=lot.id,
        user_proprietaire_id=vendeur.id,
    )
    session.add(ligne)
    session.commit()
    vendre(
        session,
        [lot],
        [vendeur],
        [acheteur],
        devenirs=[{"compte_id": vendeur.id, "devenir": devenir}],
    )
    objet = rattacher(TYPES_ACCES["telecommande"], ligne, session)
    assert (objet.lot_id, objet.user_id) == (lot.id, vendeur.id if garde else None)
