"""Un bloc par personne dans l'écran des baux : la clé `locataire_cle` (BailOut).

L'arrivant que le conseil saisit sur son appartement, sa cave et son parking a trois
baux : l'Espace CS en faisait trois cartes, car le site ne réunissait que les baux d'un
même COMPTE. La clé se calcule désormais dans l'API (`utils/locataire_du_bail.
champs_du_locataire`), selon la règle des fiches (#3921) : le même nom complet, à la
casse et aux accents près, est la même personne. Le site et les apps la lisent.
"""

from __future__ import annotations

from datetime import date

from app.models.core import LocationBail
from app.routers.bailleur.arrivants import ArrivantCreate, baux_du_conseil, enregistrer_arrivant
from app.utils.locataire_du_bail import rattacher_compte
from tests.aides_base import compte
from tests.aides_location import lot_neuf
from tests.conftest import requete_de_test

ARRIVEE = date(2026, 12, 15)


def _saisir(session, auteur, lots, **champs):
    data = ArrivantCreate(lot_ids=[lot.id for lot in lots], date_entree=ARRIVEE, **champs)
    return enregistrer_arrivant(requete_de_test("/bailleur/arrivants"), data, auteur, session)


def _conseil(session):
    return compte(session, prefixe="cs", roles_json="conseil_syndical")


def test_un_arrivant_saisi_sur_trois_lots_est_une_seule_personne(session):
    cs = _conseil(session)
    lots = [lot_neuf(session, n) for n in ("P-10", "P-421", "P-452")]

    servis = _saisir(session, cs, lots, locataire_nom="Exemple", locataire_prenom="Alice")

    assert len(servis) == 3
    assert len({b.locataire_cle for b in servis}) == 1
    assert {b.locataire_cle for b in baux_du_conseil(cs, session)} == {servis[0].locataire_cle}


def test_la_casse_et_les_accents_ne_font_pas_deux_personnes(session):
    cs = _conseil(session)
    (un,) = _saisir(
        session, cs, [lot_neuf(session, "P-1")], locataire_nom="Ébert", locataire_prenom="Alice"
    )
    (deux,) = _saisir(
        session, cs, [lot_neuf(session, "P-2")], locataire_nom="EBERT", locataire_prenom="alice"
    )

    assert un.locataire_cle == deux.locataire_cle


def test_deux_noms_sont_deux_personnes(session):
    cs = _conseil(session)
    (un,) = _saisir(session, cs, [lot_neuf(session, "P-3")], locataire_nom="Exemple")
    (deux,) = _saisir(session, cs, [lot_neuf(session, "P-4")], locataire_nom="Modèle")

    assert un.locataire_cle != deux.locataire_cle


def test_un_compte_est_une_personne_par_son_identifiant(session):
    cs = _conseil(session)
    locataire = compte(session, prefixe="loc")
    (servi,) = _saisir(session, cs, [lot_neuf(session, "P-5")], locataire_nom="Exemple")
    ligne = session.get(LocationBail, servi.id)
    rattacher_compte(ligne, locataire.id)
    session.add(ligne)
    session.commit()

    (relu,) = baux_du_conseil(cs, session)
    assert relu.locataire_cle == f"compte:{locataire.id}"
