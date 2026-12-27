"""Les badges du registre que le conseil confie au locataire arrivant (#3934).

Ce que le test tient, par les routes de `routers/bailleur/acces_conseil` :

- le conseil confie et reprend les badges du LOT du bail tant que le lot n'a aucun
  copropriétaire inscrit — un Vigik pour l'appartement, une télécommande pour le parking ;
- dès qu'un copropriétaire est inscrit (seul, ou à deux), le conseil lit et n'écrit plus :
  « le copropriétaire est seul maître » ; le droit servi (`acces_par_le_conseil`) dit la
  même chose que le refus ;
- chaque remise et chaque retour garde son auteur, et la fin du bail aussi ; un bail
  supprimé n'emporte pas l'historique ;
- le copropriétaire qui reprend le bail lit ce que le conseil a fait, et reprend le badge ;
- le badge remis à un locataire sans compte lui revient à son inscription (`mon-bail`).
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.acces import RemiseAcces
from app.models.core import LocationBail, Telecommande, TypeLien, TypeLot, Vigik
from app.routers.bailleur.acces import (
    TransfertAccesIn,
    historique_des_acces,
    recuperer_acces,
)
from app.routers.bailleur.vue_locataire import mon_bail
from app.routers.bailleur.acces_conseil import (
    acces_du_lot,
    historique_du_lot,
    remettre_acces,
    rendre_acces,
)
from app.routers.bailleur.arrivants import baux_du_conseil, terminer_arrivant
from app.routers.bailleur.baux import supprimer_bail
from app.routers.bailleur.commun import BailTerminer
from app.utils import noms
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
from app.utils.locataire_du_bail import rattacher_compte
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi as _arrivant
from tests.aides_location import conseil as _conseil
from tests.aides_location import lot_neuf as _lot
from tests.aides_location import rattacher_au_lot


def _badge(session, modele, lot, code: str):
    badge = modele(code=code, lot_id=lot.id)
    session.add(badge)
    session.commit()
    session.refresh(badge)
    return badge


def _parking(session, numero: str):
    lot = _lot(session, numero)
    lot.type = TypeLot.parking
    session.add(lot)
    session.commit()
    return lot


def _servi(session, cs, bail_id):
    return next(b for b in baux_du_conseil(cs, session) if b.id == bail_id)


def test_le_conseil_confie_le_vigik_de_l_appartement_et_la_tc_du_parking(session):
    cs = _conseil(session)
    appart, parking = _lot(session, "11"), _parking(session, "411")
    vigik = _badge(session, Vigik, appart, "V-11")
    tc = _badge(session, Telecommande, parking, "T-411")
    autre = _badge(session, Telecommande, _lot(session, "12"), "T-12")  # d'un autre lot

    bail_appart = _arrivant(session, cs, appart)
    bail_parking = _arrivant(session, cs, parking)
    assert _servi(session, cs, bail_appart.id).acces_par_le_conseil

    assert [a.code for a in acces_du_lot(bail_appart.id, cs, session)] == ["V-11"]
    assert [a.code for a in acces_du_lot(bail_parking.id, cs, session)] == ["T-411"]
    #  Un badge d'un autre lot n'est candidat que si le bail l'a déjà reçu.
    autre.chez_locataire, autre.bail_id = True, bail_parking.id
    session.add(autre)
    session.commit()
    assert {a.code for a in acces_du_lot(bail_parking.id, cs, session)} == {"T-411", "T-12"}

    remettre_acces(bail_appart.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)
    remettre_acces(bail_parking.id, TransfertAccesIn(tc_ids=[tc.id]), cs, session)
    session.refresh(vigik)
    assert vigik.chez_locataire and vigik.bail_id == bail_appart.id

    (ligne,) = historique_du_lot(bail_appart.id, cs, session)
    assert (ligne.code, ligne.geste) == ("V-11", "remis")
    assert ligne.auteur == noms.nom_affiche(cs.prenom, cs.nom)

    rendre_acces(bail_appart.id, TransfertAccesIn(), cs, session)
    session.refresh(vigik)
    assert not vigik.chez_locataire and vigik.user_id is None
    assert [r.geste for r in historique_du_lot(bail_appart.id, cs, session)] == ["rendu", "remis"]


@pytest.mark.parametrize("inscrits", [1, 2])
def test_un_coproprietaire_inscrit_reprend_la_main(session, inscrits):
    cs = _conseil(session)
    appart = _lot(session, "21")
    vigik = _badge(session, Vigik, appart, "V-21")
    bail = _arrivant(session, cs, appart)
    remettre_acces(bail.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)

    proprios = [compte(session, prefixe=f"proprio{i}") for i in range(inscrits)]
    for p in proprios:
        rattacher_au_lot(session, p, appart, TypeLien.propriétaire)
    adopter_baux_sans_bailleur(session)
    session.commit()

    #  Le droit servi et le refus disent la même chose.
    assert not _servi(session, cs, bail.id).acces_par_le_conseil
    for geste in (remettre_acces, rendre_acces):
        with pytest.raises(HTTPException) as refus:
            geste(bail.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)
        assert refus.value.status_code == 403
    #  Il lit encore.
    assert [a.code for a in acces_du_lot(bail.id, cs, session)] == ["V-21"]

    if inscrits == 1:
        (proprio,) = proprios
        #  Le copropriétaire lit ce que le conseil a fait, et reprend le badge.
        assert [r.geste for r in historique_des_acces(bail.id, proprio, session)] == ["remis"]
        recuperer_acces(bail.id, TransfertAccesIn(), proprio, session)
        session.refresh(vigik)
        assert vigik.user_id == proprio.id and not vigik.chez_locataire
        auteurs = {r.geste: r.acteur_id for r in session.exec(select(RemiseAcces)).all()}
        assert auteurs == {"remis": cs.id, "rendu": proprio.id}


def test_la_fin_et_la_suppression_du_bail_gardent_l_historique(session):
    cs = _conseil(session)
    appart = _lot(session, "31")
    vigik = _badge(session, Vigik, appart, "V-31")
    bail = _arrivant(session, cs, appart)
    remettre_acces(bail.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)

    terminer_arrivant(bail.id, BailTerminer(date_sortie_reelle=date(2026, 12, 20)), cs, session)
    rendu, _remis = historique_du_lot(bail.id, cs, session)
    assert (rendu.geste, rendu.auteur) == ("rendu", None)
    #  Un bail terminé ne reçoit plus rien : le droit servi le dit, la route le refuse.
    assert not _servi(session, cs, bail.id).acces_par_le_conseil
    with pytest.raises(HTTPException) as refus:
        remettre_acces(bail.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)
    assert refus.value.status_code == 403

    supprimer_bail(bail.id, cs, session)
    assert len(session.exec(select(RemiseAcces)).all()) == 2


def test_le_badge_remis_sans_compte_revient_au_locataire_inscrit(session):
    cs = _conseil(session)
    appart = _lot(session, "41")
    vigik = _badge(session, Vigik, appart, "V-41")
    bail = _arrivant(session, cs, appart)
    remettre_acces(bail.id, TransfertAccesIn(vigik_ids=[vigik.id]), cs, session)

    locataire = compte(session, prefixe="locataire")
    servi = session.get(LocationBail, bail.id)
    rattacher_compte(servi, locataire.id)
    session.add(servi)
    session.commit()
    assert [a.code for a in mon_bail(locataire, session).acces] == ["V-41"]
