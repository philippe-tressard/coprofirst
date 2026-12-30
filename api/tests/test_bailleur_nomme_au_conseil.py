"""Espace CS › Baux nomme le bailleur à côté du locataire (`bailleur_nom_affiche`).

La plupart des propriétaires n'ont pas de compte : leur nom se lit alors au fichier des lots,
par le calcul des seconds locataires (`utils/proprietaires_du_lot`). Ce qui n'est pas su reste
vide — un lot vendu après la fin d'un bail nommerait sinon l'acheteur.
"""

from __future__ import annotations

from app.models.core import LocationBail, StatutBail, TypeLien
from app.routers.bailleur.arrivants import baux_du_conseil
from app.routers.bailleur.commun import BailOut
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf, rattacher_au_lot
from tests.aides_second_locataire import au_fichier


def _proprietaire(session, lot, prenom, nom="Durand"):
    qui = compte(session, prefixe=prenom.lower(), prenom=prenom, nom=nom)
    rattacher_au_lot(session, qui, lot, TypeLien.propriétaire)
    return qui


def _terminer(session, bail_id) -> None:
    ligne = session.get(LocationBail, bail_id)
    ligne.statut = StatutBail.termine
    session.add(ligne)
    session.commit()


def _servi(session, cs) -> str:
    (bail,) = baux_du_conseil(cs, session)
    return bail.bailleur_nom_affiche


def test_sans_compte_le_bailleur_est_celui_du_fichier_des_lots(session):
    cs, lot = conseil(session), lot_neuf(session, "N-1")
    au_fichier(session, lot)

    assert arrivant_saisi(session, cs, lot).bailleur_nom_affiche == "Paul MARTIN"
    assert _servi(session, cs) == "Paul MARTIN"


def test_le_compte_du_bailleur_fait_foi_sur_le_fichier(session):
    cs, lot = conseil(session), lot_neuf(session, "N-2")
    au_fichier(session, lot)
    _proprietaire(session, lot, "Claire")
    arrivant_saisi(session, cs, lot)

    assert _servi(session, cs) == "Claire DURAND"


def test_deux_coproprietaires_inscrits_sont_nommes_tous_les_deux(session):
    cs, lot = conseil(session), lot_neuf(session, "N-3")
    _proprietaire(session, lot, "Claire")
    _proprietaire(session, lot, "Alain")
    bail = arrivant_saisi(session, cs, lot)

    assert bail.bailleur_id is None
    assert _servi(session, cs) == "Alain DURAND, Claire DURAND"


def test_personne_ne_connait_le_bailleur_rien_n_est_invente(session):
    cs = conseil(session)
    arrivant_saisi(session, cs, lot_neuf(session, "N-4"))

    assert _servi(session, cs) == ""


def test_un_bail_termine_sans_bailleur_ne_nomme_pas_le_proprietaire_d_aujourd_hui(session):
    cs, lot = conseil(session), lot_neuf(session, "N-5")
    bail = arrivant_saisi(session, cs, lot)
    _terminer(session, bail.id)
    _proprietaire(session, lot, "Claire")

    assert _servi(session, cs) == ""


def test_un_bail_termine_garde_le_bailleur_qu_il_porte(session):
    cs, lot = conseil(session), lot_neuf(session, "N-6")
    _proprietaire(session, lot, "Claire")
    _terminer(session, arrivant_saisi(session, cs, lot).id)

    assert _servi(session, cs) == "Claire DURAND"


def test_le_nom_n_est_servi_qu_au_conseil():
    #  `BailOut` répond aux routes du bailleur : le nom du fichier des lots n'y a pas sa place.
    assert "bailleur_nom_affiche" not in BailOut.model_fields
