"""Un bail sans date d'entrée connue (#3956).

La base garde le vide ; l'API sert le jour de la saisie — les apps publiées décodent une
date obligatoire — et dit, à côté, que ce n'est pas la date d'entrée.
"""

from __future__ import annotations

import json
from datetime import date

from app import contrat
from app.models.core import LocationBail, TypeLien
from app.routers.admin.fiches_lecture import Nommeur, baux_fiche
from app.routers.bailleur.vue_locataire import mon_bail
from app.routers.bailleur.arrivants import corriger_arrivant
from app.routers.bailleur import baux
from app.routers.bailleur.commun import BailCreateMulti, BailTerminer, BailUpdate
from app.utils import horloge
from app.utils.locataire_du_bail import baux_saisis_pour, rattacher_compte
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf, rattacher_au_lot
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
    lignes = [session.get(LocationBail, i) for i in (inconnue.id, date_connue.id)]
    lus = baux_fiche(Nommeur(session, "fr", cs), lignes)
    assert [(b.id, b.date_entree_connue) for b in lus] == [
        (date_connue.id, True),
        (inconnue.id, False),
    ]


def test_une_entree_inconnue_ne_separe_pas_les_baux_d_un_meme_arrivant(session):
    """Son logement daté, sa cave non : à son inscription, les deux baux sont les siens."""
    cs, lots = conseil(session), [lot_neuf(session, n) for n in ("76", "77", "78")]
    arrivant_saisi(session, cs, lots[0], date_entree=date(2020, 5, 1))
    arrivant_saisi(session, cs, lots[1], date_entree=None)
    locataire = compte(session, prefixe="locataire", nom="Durand")
    ids = [lot.id for lot in lots]
    assert [b.lot_id for b in baux_saisis_pour(session, locataire, ids)] == ids[:2]
    #  Deux dates CONNUES et différentes restent deux foyers.
    arrivant_saisi(session, cs, lots[2], date_entree=date(2023, 5, 1))
    assert baux_saisis_pour(session, locataire, ids) == []


#  Les sept lectures de bail que décodent les apps publiées, avec une date OBLIGATOIRE.
_ROUTES_DES_APPS = (
    ("post", "/bailleur/baux/creer-multi", "201"),
    ("get", "/bailleur/baux/{bail_id}", "200"),
    ("patch", "/bailleur/baux/{bail_id}", "200"),
    ("post", "/bailleur/baux/{bail_id}/terminer", "200"),
    ("get", "/bailleur/mes-baux", "200"),
    ("get", "/bailleur/mon-bail", "200"),
    ("get", "/bailleur/tous-les-baux", "200"),
)


def test_les_sept_routes_des_apps_servent_toujours_une_date(session):
    cs, bailleur = conseil(session), compte(session, prefixe="bailleur")
    locataire = compte(session, prefixe="locataire")
    lot = lot_neuf(session, "75")
    rattacher_au_lot(session, bailleur, lot, TypeLien.propriétaire)
    requete = requete_de_test("/bailleur/baux")

    (cree,) = baux.creer_bail_multi(requete, BailCreateMulti(lot_ids=[lot.id]), bailleur, session)
    bail = session.get(LocationBail, cree.id)
    rattacher_compte(bail, locataire.id)
    session.add(bail)
    session.commit()
    servis = [
        cree,
        baux.get_bail(bail.id, bailleur, session),
        baux.update_bail(requete, bail.id, BailUpdate(notes="relu"), bailleur, session),
        *baux.mes_baux(bailleur, session),
        *baux.tous_les_baux(cs, session),
        mon_bail(locataire, session),
        baux.terminer_bail(
            bail.id, BailTerminer(date_sortie_reelle=horloge.aujourd_hui()), bailleur, session
        ),
    ]
    assert session.get(LocationBail, bail.id).date_entree is None
    assert [(s.date_entree, s.date_entree_connue) for s in servis] == [
        (horloge.aujourd_hui(), False)
    ] * len(_ROUTES_DES_APPS)


def test_le_contrat_des_sept_routes_garde_la_date_obligatoire():
    from app.main import app

    reference = contrat.contrat_publie(app.openapi())
    schemas = reference["components"]["schemas"]
    for methode, chemin, statut in _ROUTES_DES_APPS:
        reponse = reference["paths"][chemin][methode]["responses"][statut]
        corps = json.dumps(reponse["content"]["application/json"]["schema"])
        lus = [nom for nom in schemas if f'"#/components/schemas/{nom}"' in corps]
        assert lus, f"{methode} {chemin} : aucun schéma lu"
        for nom in lus:
            champ = schemas[nom]["properties"]["date_entree"]
            assert (champ["type"], champ["format"]) == ("string", "date"), nom
            assert "date_entree" in schemas[nom]["required"], nom
