"""Un bail sans date d'entrée connue (#3956).

La base garde le vide ; l'API sert le jour de la saisie — les apps publiées décodent une
date obligatoire — et dit, à côté, que ce n'est pas la date d'entrée.
"""

from __future__ import annotations

from datetime import date

from app.models.core import LocationBail
from app.routers.admin.fiches_lecture import Nommeur, baux_fiche
from app.routers.bailleur.acces import mon_bail
from app.routers.bailleur.arrivants import corriger_arrivant
from app.routers.bailleur.commun import BailUpdate
from app.utils import horloge
from app.utils.locataire_du_bail import rattacher_compte
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf
from tests.conftest import requete_de_test


def _corriger(session, cs, bail_id, **champs):
    requete = requete_de_test("/bailleur/arrivants")
    return corriger_arrivant(requete, bail_id, BailUpdate(**champs), cs, session)


def test_sans_date_le_jour_de_la_saisie_est_servi_et_dit_inconnu(session):
    cs = conseil(session)
    servi = arrivant_saisi(session, cs, lot_neuf(session, "71"), date_entree=None)
    assert session.get(LocationBail, servi.id).date_entree is None
    assert (servi.date_entree, servi.date_entree_connue) == (horloge.aujourd_hui(), False)

    locataire = compte(session, prefixe="locataire")
    bail = session.get(LocationBail, servi.id)
    rattacher_compte(bail, locataire.id)
    session.add(bail)
    session.commit()
    lu = mon_bail(locataire, session)
    assert (lu.date_entree, lu.date_entree_connue) == (horloge.aujourd_hui(), False)


def test_la_date_se_complete_et_une_correction_sans_elle_ne_l_efface_pas(session):
    cs = conseil(session)
    bail = arrivant_saisi(session, cs, lot_neuf(session, "72"), date_entree=None)
    complete = _corriger(session, cs, bail.id, date_entree=date(2019, 9, 1))
    assert (complete.date_entree, complete.date_entree_connue) == (date(2019, 9, 1), True)
    #  Les apps publiées corrigent sans envoyer ce champ.
    assert _corriger(session, cs, bail.id, notes="relu").date_entree == date(2019, 9, 1)


def test_les_fiches_rangent_l_entree_inconnue_en_dernier(session):
    cs = conseil(session)
    date_connue = arrivant_saisi(session, cs, lot_neuf(session, "73"))
    inconnue = arrivant_saisi(session, cs, lot_neuf(session, "74"), date_entree=None)
    baux = [session.get(LocationBail, i) for i in (inconnue.id, date_connue.id)]
    lus = baux_fiche(Nommeur(session, "fr", cs), baux)
    assert [(b.id, b.date_entree_connue) for b in lus] == [
        (date_connue.id, True),
        (inconnue.id, False),
    ]
