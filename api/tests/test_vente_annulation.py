"""Annuler une vente (#4129) : tout revient à l'identique, ou rien ne bouge."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.bailleur import GesteBail, LocationBail, RemiseObjet, StatutBail
from app.models.core import Mandat, TypeLien, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import VenteEffet, VentePartie
from app.utils import horloge
from app.utils.conservation_donnees import purger
from app.utils.suppression_compte import supprimer_compte
from app.utils.vente_annulation import annuler, motif_de_refus, oublier_les_notes
from app.utils.vente_geste import MOTIF_COMMANDE
from app.utils.vente_acheteurs import rattacher_acheteurs
from app.utils.ventes import purger_ventes
from tests.aides_location import (
    arrivant_saisi,
    conseil,
    lot_neuf,
    rattacher_au_lot,
    refus_leve,
    vigik_du_lot,
)
from tests.aides_vente import (
    BAILLEUR,
    LOCATAIRE,
    RESIDENT,
    compte_de,
    releve_de_la_base,
    vendre,
)


@pytest.fixture()
def tout(session):
    """Un vendeur dont le dernier lot porte tout ce qu'une vente change."""
    lot = lot_neuf(session, "12")
    #  Des rôles réglés à la main : l'annulation rend ceux-là, pas ceux de son profil.
    vendeur = compte_de(session, "Ancien", BAILLEUR, roles="propriétaire,résident")
    acheteur = compte_de(session, "Nouveau", LOCATAIRE)
    agence, proche = compte_de(session, "Martin", BAILLEUR), compte_de(session, "Second")
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    rattacher_au_lot(session, agence, lot, TypeLien.mandataire)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.bailleur_id, bail.notes = vendeur.id, "à lui"
    objet = RemiseObjet(bail_id=bail.id, type="cle", libelle="Clé", notes="à lui aussi")
    mandat = Mandat(
        bailleur_id=vendeur.id,
        mandataire_id=agence.id,
        lot_id=lot.id,
        date_debut=horloge.aujourd_hui() - timedelta(days=30),
        date_fin=horloge.aujourd_hui() + timedelta(days=300),
    )
    delegation = Delegation(
        mandant_id=vendeur.id, aidant_id=proche.id, statut=StatutDelegation.active
    )
    commande = CommandeAcces(user_id=vendeur.id, lot_id=lot.id, type="vigik")
    session.add_all([bail, objet, mandat, delegation, commande])
    session.commit()
    badge = vigik_du_lot(session, lot, "V-1", user_id=vendeur.id)
    return {
        "lot": lot,
        "vendeur": vendeur,
        "acheteur": acheteur,
        "bail": bail,
        "objet": objet,
        "mandat": mandat,
        "delegation": delegation,
        "commande": commande,
        "badge": badge,
    }


def test_annuler_rend_la_base_a_l_identique(session, tout):
    acteur = conseil(session)
    avant = releve_de_la_base(session)
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]], acteur=acteur)
    assert tout["commande"].motif_refus == MOTIF_COMMANDE
    assert tout["delegation"].statut == StatutDelegation.revoquee
    assert not tout["mandat"].actif
    #  Chaque nature d'effet est éprouvée : une nature neuve doit entrer dans ce test.
    from app.models.ventes import NatureEffet

    natures = set(session.exec(select(VenteEffet.nature)).all())
    assert natures == {n.value for n in NatureEffet}
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant
    assert session.exec(select(VenteEffet)).all() == []
    assert refus_leve(lambda: annuler(session, vente, acteur))[0] == 409


def test_annuler_efface_le_nom_d_un_acheteur_sans_compte(session, tout):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [("Nouveau", "Zoé")])
    annuler(session, vente, conseil(session))
    session.commit()
    parties = session.exec(select(VentePartie).where(VentePartie.vente_id == vente.id)).all()
    assert {(p.nom, p.prenom) for p in parties} == {(None, None)}
    assert (
        compte_de(session, "Nouveau", BAILLEUR, prenom="Zoé") and rattacher_acheteurs(session) == 0
    )


def _termine(session, t):
    t["bail"].statut = StatutBail.termine
    return t["bail"]


def _corrige(session, t):
    from app.models.bailleur import NatureGeste
    from app.utils.historique_bail import tracer

    tracer(session, t["bail"], NatureGeste.corrige, t["acheteur"].id)


def _remet(session, t):
    t["badge"].user_id = t["acheteur"].id
    return t["badge"]


def _perd(session, t):
    from app.utils.acces_gestes import noter_modifie

    noter_modifie(t["badge"], t["acheteur"])
    return t["badge"]


def _supprime_badge(session, t):
    session.delete(t["badge"])


def _accepte(session, t):
    t["commande"].statut = StatutCommande.acceptee
    return t["commande"]


def _change_profil(session, t):
    t["vendeur"].statut = RESIDENT
    return t["vendeur"]


def _revend(session, t):
    vendre(session, [t["lot"]], [t["acheteur"]], [("Mercier", "Lou")])


@pytest.mark.parametrize(
    ("depuis", "dit"),
    [
        (_termine, "bail"),
        (_corrige, "bail"),
        (_remet, "badge"),
        (_perd, "badge"),
        (_supprime_badge, "supprimé"),
        (_accepte, "demande de badge"),
        (_change_profil, "profil"),
        (_revend, "revendu"),
    ],
)
def test_un_geste_fait_depuis_la_vente_empeche_de_l_annuler(session, tout, depuis, dit):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    assert motif_de_refus(session, vente) is None
    change = depuis(session, tout)
    if change is not None:
        session.add(change)
    session.commit()
    session.expire_all()
    assert dit in motif_de_refus(session, vente)


@pytest.mark.parametrize("qui", ["vendeur", "acheteur"])
def test_un_vendeur_ou_un_acheteur_peut_supprimer_son_compte(session, tout, qui):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    compte_id = tout[qui].id
    supprimer_compte(session, compte_id)
    session.commit()
    session.expire_all()
    assert session.get(Utilisateur, compte_id) is None
    assert motif_de_refus(session, vente) is not None


def test_la_purge_efface_les_notes_du_vendeur_et_ferme_l_annulation(session, tout):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    assert "à lui" in set(session.exec(select(VenteEffet.note)).all())
    vente.enregistree_le -= timedelta(days=3 * 365)
    vente.date_vente -= timedelta(days=3 * 365)
    session.add(vente)
    session.commit()
    purger_ventes(session, horloge.maintenant())
    session.commit()
    assert session.exec(select(VenteEffet)).all() == []
    assert session.exec(select(VentePartie)).all() == []
    assert "trop ancienne" in motif_de_refus(session, vente)


def test_les_notes_du_vendeur_s_effacent_des_que_la_vente_ne_s_annule_plus(session, tout):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    assert oublier_les_notes(session) == 0
    session.add(_termine(session, tout))
    session.commit()
    assert motif_de_refus(session, vente) is not None
    assert purger(session, horloge.maintenant(), horloge.aujourd_hui())["ventes"] == 2
    session.commit()
    assert set(session.exec(select(VenteEffet.note)).all()) == {None}


def test_la_vente_se_lit_dans_l_historique_du_bail_et_son_annulation_aussi(session, tout):
    vente = vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    annuler(session, vente, conseil(session))
    session.commit()
    gestes = session.exec(select(GesteBail.geste).order_by(GesteBail.id)).all()
    assert gestes[-2:] == ["vendu", "vente_annulee"]
