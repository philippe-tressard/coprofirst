"""À la fin d'un bail, le courriel et le téléphone saisis s'effacent ; le nom reste (#3778).

Arbitré le 21/12/2026 (option 2, minimisation des données) : le courriel et le
téléphone d'un locataire saisi par le conseil ou le bailleur ne servent plus après
son départ ; son nom et son prénom gardent l'historique du lot et la passation des
badges. L'effacement se fait par la porte de la fin de bail
(`routers/bailleur/baux.terminer`), que les trois chemins appellent : le bailleur qui
termine, le conseil qui termine, et l'arrivant qui remplace le bail en cours. Les
baux terminés avant la version se rattrapent par la migration 0383.
"""

from __future__ import annotations

from datetime import date

from sqlmodel import select

from app.models.core import LocationBail, StatutBail
from app.routers.bailleur.arrivants import ArrivantCreate, enregistrer_arrivant, terminer_arrivant
from app.routers.bailleur.commun import BailTerminer
from app.utils.locataire_du_bail import COORDONNEES_DE_CONTACT
from tests.aides_base import compte
from tests.aides_location import lot_neuf
from tests.aides_migrations import charger_migration, jouer_pas
from tests.conftest import requete_de_test

ARRIVEE = date(2026, 12, 15)
SAISIE = {
    "locataire_nom": "Durand",
    "locataire_prenom": "Alice",
    "locataire_email": "alice.durand@exemple.test",
    "locataire_telephone": "0600000000",
}


def _arrivant(session, conseil, lot, **champs) -> LocationBail:
    data = ArrivantCreate(lot_ids=[lot.id], date_entree=ARRIVEE, **{**SAISIE, **champs})
    (servi,) = enregistrer_arrivant(requete_de_test("/bailleur/arrivants"), data, conseil, session)
    return session.get(LocationBail, servi.id)


def _sans_contact_avec_son_nom(bail: LocationBail) -> None:
    assert bail.statut == StatutBail.termine
    assert (bail.locataire_email, bail.locataire_telephone) == (None, None)
    assert (bail.locataire_prenom, bail.locataire_nom) == ("Alice", "Durand")


def test_le_contact_est_l_adresse_et_le_telephone_seulement():
    assert set(COORDONNEES_DE_CONTACT) == {"locataire_email", "locataire_telephone"}


def test_terminer_un_bail_efface_le_contact_et_garde_le_nom(session):
    conseil = compte(session, prefixe="cs", roles_json="conseil_syndical")
    bail = _arrivant(session, conseil, lot_neuf(session, "F-1"))

    terminer_arrivant(bail.id, BailTerminer(date_sortie_reelle=ARRIVEE), conseil, session)

    session.refresh(bail)
    _sans_contact_avec_son_nom(bail)


def test_l_arrivant_qui_remplace_efface_le_contact_du_bail_termine(session):
    conseil = compte(session, prefixe="cs", roles_json="conseil_syndical")
    lot = lot_neuf(session, "F-2")
    premier = _arrivant(session, conseil, lot)

    _arrivant(session, conseil, lot, locataire_nom="Martin", locataire_prenom="Paul")

    session.refresh(premier)
    _sans_contact_avec_son_nom(premier)


def test_le_bail_en_cours_garde_son_contact(session):
    conseil = compte(session, prefixe="cs", roles_json="conseil_syndical")
    bail = _arrivant(session, conseil, lot_neuf(session, "F-3"))

    assert bail.locataire_email == SAISIE["locataire_email"]
    assert bail.locataire_telephone == SAISIE["locataire_telephone"]


def test_la_0383_rattrape_les_baux_deja_termines_et_se_rejoue(session):
    lot = lot_neuf(session, "F-4")
    termine = LocationBail(lot_id=lot.id, date_entree=ARRIVEE, statut=StatutBail.termine, **SAISIE)
    actif = LocationBail(lot_id=lot.id, date_entree=ARRIVEE, **SAISIE)
    session.add_all([termine, actif])
    session.commit()
    migration = charger_migration("0383")

    for _ in range(2):  # idempotente : un second passage ne change rien
        jouer_pas(session.get_bind(), migration.upgrade)

    session.expire_all()
    baux = {b.statut: b for b in session.exec(select(LocationBail)).all()}
    _sans_contact_avec_son_nom(baux[StatutBail.termine])
    assert baux[StatutBail.actif].locataire_email == SAISIE["locataire_email"]
    assert baux[StatutBail.actif].locataire_telephone == SAISIE["locataire_telephone"]
