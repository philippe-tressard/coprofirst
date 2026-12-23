"""Le locataire d'un bail « en main » au parc, et les badges qui suivent au remplacement (#3958).

- le conseil consigne le locataire du bail du lot, inscrit ou NON, copropriétaire inscrit ou
  non ; la liste le nomme ; chaque remise et chaque retour garde son auteur ;
- jamais le bail d'un autre lot, ni un bail terminé, ni deux mains à la fois ;
- au remplacement, les badges de l'ancien passent au nouveau, ceux d'avant le bail compris ;
  un badge perdu ne suit pas, celui du conjoint inscrit n'est pas touché ;
- l'ancien locataire inscrit ne porte plus rien : son lien au lot s'éteint.

Personnes et codes fictifs.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.acces import RemiseAcces
from app.models.core import LocationBail, StatutAcces, TypeLien
from app.routers.acces.parc import (
    AccesAdminBody,
    creer_acces_admin,
    list_vigiks,
    modifier_acces_admin,
)
from app.routers.bailleur.arrivants import (
    ArrivantCreate,
    corriger_arrivant,
    enregistrer_arrivant,
    terminer_arrivant,
)
from app.routers.bailleur.commun import BailTerminer, BailUpdate
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.porteurs_acces import porteurs
from app.utils.types_acces import VIGIK
from tests.aides_base import compte
from tests.aides_location import (
    ARRIVEE,
    arrivant_saisi,
    conseil,
    lot_neuf,
    rattacher_au_lot,
    vigik_du_lot,
)
from tests.conftest import requete_de_test


def _locataire(session, nom: str):
    return compte(session, prefixe=nom.lower(), nom=nom, statut="locataire")


def _patch(session, cs, badge, **champs):
    return modifier_acces_admin(badge.id, AccesAdminBody(**champs), cs, VIGIK, session)


def _gestes(session, badge):
    lignes = session.exec(
        select(RemiseAcces).where(RemiseAcces.objet_id == badge.id).order_by(RemiseAcces.id)
    ).all()
    return [(r.geste, r.bail_id, r.acteur_id) for r in lignes]


def _main(session, badge):
    session.refresh(badge)
    return (badge.chez_locataire, badge.bail_id, badge.user_id)


# ── Le parc ─────────────────────────────────────────────────────────────────


def test_le_conseil_consigne_un_locataire_sans_compte_puis_le_retire(session):
    """Copropriétaire inscrit : le parc le permet (décidé le 23/12/2026), l'écran Baux non."""
    cs, lot = conseil(session), lot_neuf(session, "71")
    rattacher_au_lot(session, compte(session, prefixe="proprio"), lot, TypeLien.propriétaire)
    badge = vigik_du_lot(session, lot, "P-71")
    bail = arrivant_saisi(session, cs, lot, locataire_prenom="Odile", locataire_nom="Mercier")

    servi = _patch(session, cs, badge, bail_id=bail.id)
    assert (servi.bail_id, servi.locataire_nom) == (bail.id, "Odile MERCIER")
    assert list_vigiks(session, cs)[0].locataire_nom == "Odile MERCIER"
    assert _main(session, badge) == (True, bail.id, None)
    #  Enregistrer de nouveau la même chose n'écrit pas une seconde remise.
    _patch(session, cs, badge, bail_id=bail.id, commentaire="vu")
    assert _gestes(session, badge) == [("remis", bail.id, cs.id)]

    _patch(session, cs, badge, bail_id=0, porteur_id=0)
    assert _main(session, badge) == (False, None, None)
    assert _gestes(session, badge)[-1] == ("rendu", bail.id, cs.id)


def test_un_badge_cree_en_main_du_locataire(session):
    cs, lot = conseil(session), lot_neuf(session, "72")
    bail = arrivant_saisi(session, cs, lot)
    corps = AccesAdminBody(code="P-72", lot_id=lot.id, bail_id=bail.id)
    servi = creer_acces_admin(corps, cs, VIGIK, session)
    assert (servi.chez_locataire, servi.bail_id) == (True, bail.id)


def test_les_saisies_refusees(session):
    cs, lot, autre = conseil(session), lot_neuf(session, "73"), lot_neuf(session, "74")
    badge = vigik_du_lot(session, lot, "P-73")
    bail, ailleurs = arrivant_saisi(session, cs, lot), arrivant_saisi(session, cs, autre)
    terminer_arrivant(bail.id, BailTerminer(), cs, session)
    for champs, code in (
        ({"bail_id": ailleurs.id}, 422),  # le bail d'un autre lot
        ({"bail_id": bail.id}, 400),  # un bail terminé
        ({"bail_id": ailleurs.id, "porteur_id": cs.id}, 422),  # deux mains
    ):
        with pytest.raises(HTTPException) as refus:
            _patch(session, cs, badge, **champs)
        assert refus.value.status_code == code, champs
        session.rollback()
    assert _main(session, badge) == (False, None, None)


@pytest.mark.parametrize("champs", [{"statut": StatutAcces.perdu}, {"commentaire": "vu"}])
@pytest.mark.parametrize("nature", ["appartement", "parking"])
@pytest.mark.parametrize(
    "compte_du_locataire, chez_lui", [(False, True), (True, True), (True, False)]
)
def test_corriger_un_badge_deja_chez_le_locataire(
    session, champs, nature, compte_du_locataire, chez_lui
):
    """L'écran DÉDUIT le bail d'un badge remis avant lui (l'import, la déclaration), et l'envoie
    à chaque enregistrement : ce n'est ni une remise, ni un transfert à refuser."""
    cs, lot = conseil(session), lot_neuf(session, "79")
    lot.type = nature
    session.add(lot)
    locataire = _locataire(session, "Deja") if compte_du_locataire else None
    designe = {"locataire_nom": None, "locataire_id": locataire.id} if locataire else {}
    bail = arrivant_saisi(session, cs, lot, **designe)
    porteur = locataire.id if locataire else None
    badge = vigik_du_lot(session, lot, "D-79", chez_locataire=chez_lui, user_id=porteur)

    #  Le corps de `corpsDeSaisie` en correction : lot et bail partent toujours.
    _patch(session, cs, badge, bail_id=bail.id, lot_id=lot.id, prestataire_id=0, **champs)

    assert _main(session, badge) == (True, bail.id, porteur)
    assert badge.statut == champs.get("statut", StatutAcces.actif)
    assert _gestes(session, badge) == []


# ── La fin, le remplacement ─────────────────────────────────────────────────


def test_au_remplacement_les_badges_passent_au_nouveau(session):
    cs, lot = conseil(session), lot_neuf(session, "75")
    ancien, conjoint = _locataire(session, "Ancien"), _locataire(session, "Conjoint")
    rattacher_au_lot(session, ancien, lot, TypeLien.locataire)
    un = arrivant_saisi(session, cs, lot, locataire_nom=None, locataire_id=ancien.id)
    du_bail = vigik_du_lot(session, lot, "R-1")
    _patch(session, cs, du_bail, bail_id=un.id)
    importe = vigik_du_lot(session, lot, "R-2", chez_locataire=True)
    declare = vigik_du_lot(session, lot, "R-3", chez_locataire=True, user_id=ancien.id)
    d_un_autre = vigik_du_lot(session, lot, "R-4", chez_locataire=True, user_id=conjoint.id)
    perdu = vigik_du_lot(
        session, lot, "R-5", chez_locataire=True, user_id=ancien.id, statut=StatutAcces.perdu
    )
    chez_le_bailleur = vigik_du_lot(session, lot, "R-6")
    d_un_autre_lot = vigik_du_lot(
        session, lot_neuf(session, "80"), "R-7", chez_locataire=True, user_id=ancien.id
    )

    deux = arrivant_saisi(session, cs, lot, locataire_nom="Nouveau")

    for badge in (du_bail, importe, declare):
        assert _main(session, badge) == (True, deux.id, None), badge.code
        assert _gestes(session, badge)[-2:] == [
            ("rendu", un.id, None),
            ("remis", deux.id, cs.id),
        ]
        assert ancien.id not in porteurs(session, badge)
    assert _main(session, d_un_autre) == (True, None, conjoint.id)
    assert _main(session, perdu) == (False, None, None)
    assert _main(session, chez_le_bailleur) == (False, None, None)
    assert _main(session, d_un_autre_lot) == (True, None, ancien.id)
    assert _gestes(session, d_un_autre_lot) == []
    assert liens_actifs_de(session, ancien.id) == []


@pytest.mark.parametrize(
    "cas", ["loue encore le parking", "parking remplacé", "parking à un autre"]
)
def test_le_badge_d_un_autre_lot_ne_suit_que_le_bail_de_ce_lot(session, cas):
    """Le bailleur remet par le bail du logement la télécommande du parking, loué à part : elle
    ne passe jamais à qui ne loue que le logement. Elle reste à qui loue encore le parking, suit
    son bail s'il est remplacé avec le logement, et revient au bailleur sinon."""
    cs, logement, parking = conseil(session), lot_neuf(session, "77"), lot_neuf(session, "78")
    ancien = arrivant_saisi(session, cs, logement, locataire_nom="Ancien")
    nom = "Durand" if cas == "parking à un autre" else "Ancien"
    du_parking = arrivant_saisi(session, cs, parking, locataire_nom=nom)
    badge = vigik_du_lot(session, parking, "R-20", chez_locataire=True, bail_id=ancien.id)
    sans_lot = vigik_du_lot(session, logement, "R-21", chez_locataire=True, bail_id=ancien.id)
    sans_lot.lot_id = None
    session.add(sans_lot)
    session.commit()

    lots = [logement.id, parking.id] if cas == "parking remplacé" else [logement.id]
    saisie = ArrivantCreate(lot_ids=lots, date_entree=ARRIVEE, locataire_nom="Nouveau")
    baux = enregistrer_arrivant(requete_de_test("/bailleur/arrivants"), saisie, cs, session)

    du_lot = {b.lot_id: b.id for b in baux}
    attendu = {
        "loue encore le parking": (True, du_parking.id, None),
        "parking remplacé": (True, du_lot.get(parking.id), None),
        "parking à un autre": (False, None, None),
    }
    assert _main(session, badge) == attendu[cas]
    assert _main(session, sans_lot) == (True, du_lot[logement.id], None)


def test_un_bail_ressaisi_pour_la_meme_personne_garde_son_lien(session):
    cs, lot = conseil(session), lot_neuf(session, "76")
    compte_loc = _locataire(session, "Fidèle")
    rattacher_au_lot(session, compte_loc, lot, TypeLien.locataire)
    arrivant_saisi(session, cs, lot, locataire_nom=None, locataire_id=compte_loc.id)
    arrivant_saisi(session, cs, lot, locataire_nom="FIDELE", locataire_prenom=compte_loc.prenom)
    assert len(liens_actifs_de(session, compte_loc.id)) == 1


def test_a_la_fin_du_bail_les_badges_d_avant_le_bail_reviennent_aussi(session):
    cs, lot = conseil(session), lot_neuf(session, "77")
    badge = vigik_du_lot(session, lot, "F-77", chez_locataire=True)
    bail = arrivant_saisi(session, cs, lot)
    terminer_arrivant(bail.id, BailTerminer(), cs, session)
    assert _main(session, badge) == (False, None, None)


def test_terminer_un_bail_deja_termine_ne_reprend_rien_au_locataire_en_place(session):
    """Un écran resté ouvert termine une seconde fois le bail d'avant."""
    cs, lot = conseil(session), lot_neuf(session, "79")
    un = arrivant_saisi(session, cs, lot, locataire_nom="Ancien")
    arrivant_saisi(session, cs, lot, locataire_nom="Nouveau")
    badge = vigik_du_lot(session, lot, "R-22", chez_locataire=True)
    terminer_arrivant(un.id, BailTerminer(), cs, session)
    assert _main(session, badge) == (True, None, None)
    assert _gestes(session, badge) == []


def test_changer_le_compte_du_bail_change_le_detenteur_de_ses_badges(session):
    cs, lot = conseil(session), lot_neuf(session, "78")
    a, b = _locataire(session, "Alpha"), _locataire(session, "Beta")
    badge = vigik_du_lot(session, lot, "C-78")
    bail = arrivant_saisi(session, cs, lot, locataire_nom=None, locataire_id=a.id)
    _patch(session, cs, badge, bail_id=bail.id)
    assert _main(session, badge)[2] == a.id
    requete = requete_de_test("/bailleur/arrivants")
    corriger_arrivant(requete, bail.id, BailUpdate(locataire_id=b.id), cs, session)
    assert _main(session, badge)[2] == b.id
    assert session.get(LocationBail, bail.id).locataire_id == b.id
