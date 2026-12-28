"""Le badge d'un lot suit le bail de CE lot, même remis par un autre bail (#3968).

La fenêtre « Accès » du bailleur propose les badges de TOUS ses lots : la télécommande d'un
parking se remet par le bail du logement. Quand le parking changeait seul de locataire, elle
restait au nom de l'ancien, et le nouveau en était porteur aussi — deux porteurs, un objet.

- parking remplacé : elle passe au nouveau locataire du parking, retour et remise tracés ;
- bail du parking terminé sans suite : elle revient au bailleur ;
- bail du LOGEMENT terminé ou remplacé, parking encore loué : elle reste à la personne, sous
  son bail du parking ;
- un badge perdu ne suit pas ; celui qu'une AUTRE personne tient de son bail n'est pas touché.

Personnes et codes fictifs.
"""

from __future__ import annotations

import pytest

from app.models.acces import Telecommande
from app.models.core import LocationBail, StatutAcces, TypeLien, TypeLot
from app.routers.bailleur.acces import TransfertAccesIn, transferer_acces
from app.routers.bailleur.arrivants import terminer_arrivant
from app.routers.bailleur.baux import supprimer_bail, terminer_bail
from app.routers.bailleur.commun import BailTerminer
from app.utils.locataire_du_bail import meme_locataire
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.porteurs_acces import porteurs
from tests.aides_base import compte
from tests.aides_vente import vente_enregistree
from tests.aides_location import (
    arrivant_saisi,
    conseil,
    en_main,
    gestes_traces,
    lot_neuf,
    rattacher_au_lot,
    vigik_du_lot,
)


@pytest.fixture
def location(session):
    """Un bailleur, son logement et son parking loués à la même personne ; la télécommande du
    parking, remise par le bail du LOGEMENT."""

    class L:
        cs = conseil(session)
        bailleur = compte(session, prefixe="bailleur", statut="copropriétaire_bailleur")
        logement, parking = lot_neuf(session, "301"), lot_neuf(session, "302")
        ancien = compte(session, prefixe="ancien", nom="Ancien", statut="locataire")

        def louer(self, lot, **qui):
            return arrivant_saisi(session, self.cs, lot, **{"locataire_nom": None, **qui})

        def remettre(self, bail, code="TC-302"):
            tc = Telecommande(code=code, lot_id=self.parking.id)
            session.add(tc)
            session.commit()
            corps = TransfertAccesIn(tc_ids=[tc.id])
            assert transferer_acces(bail.id, corps, self.bailleur, session)
            session.refresh(tc)
            assert tc.bail_id == bail.id
            return tc

        def tout_louer(self, **qui):
            """Les baux du logement et du parking, et la télécommande remise par le premier."""
            qui = qui or {"locataire_id": self.ancien.id}
            baux = [self.louer(lot, **qui) for lot in (self.logement, self.parking)]
            return *baux, self.remettre(baux[0])

    L.parking.type = TypeLot.parking
    session.add(L.parking)
    for lot in (L.logement, L.parking):
        rattacher_au_lot(session, L.bailleur, lot, TypeLien.propriétaire)
    return L()


def _quitter_le_parking(session, location) -> None:
    """Le bailleur du logement n'a plus le parking."""
    lien = lien_compte_lot(session, location.bailleur.id, location.parking.id)
    lien.actif = False
    session.add(lien)
    session.commit()


@pytest.mark.parametrize("avec_compte", [True, False], ids=["inscrit", "sans compte"])
def test_le_parking_remplace_emporte_sa_telecommande(session, location, avec_compte):
    qui = {"locataire_id": location.ancien.id} if avec_compte else {"locataire_nom": "Mercier"}
    du_logement, _, tc = location.tout_louer(**qui)
    nouveau = compte(session, prefixe="nouveau", nom="Nouveau", statut="locataire")

    suite = location.louer(location.parking, locataire_id=nouveau.id)

    assert en_main(session, tc) == (True, suite.id, nouveau.id)
    assert porteurs(session, tc) == {location.bailleur.id, nouveau.id}
    #  Le bail du logement continue : son historique dit QUI a repris, pas « à la fin du bail ».
    assert gestes_traces(session, tc) == [
        ("remis", du_logement.id, location.bailleur.id),
        ("rendu", du_logement.id, location.cs.id),
        ("remis", suite.id, location.cs.id),
    ]


@pytest.mark.parametrize("par", ["conseil", "bailleur"])
def test_le_parking_libere_rend_sa_telecommande_au_bailleur(session, location, par):
    du_logement, du_parking, tc = location.tout_louer()

    if par == "conseil":
        acteur = location.cs
        terminer_arrivant(du_parking.id, BailTerminer(), acteur, session)
    else:
        acteur = location.bailleur
        terminer_bail(du_parking.id, BailTerminer(), acteur, session)

    assert en_main(session, tc) == (False, None, location.bailleur.id)
    assert location.ancien.id not in porteurs(session, tc)
    assert gestes_traces(session, tc)[-1] == ("rendu", du_logement.id, acteur.id)


@pytest.mark.parametrize("par", ["conseil", "bailleur", "remplacement"])
def test_le_logement_quitte_laisse_la_telecommande_du_parking_encore_loue(session, location, par):
    du_logement, du_parking, tc = location.tout_louer()
    vigik = vigik_du_lot(
        session, location.logement, "V-301", chez_locataire=True, bail_id=du_logement.id
    )

    acteur = location.cs
    if par == "conseil":
        terminer_arrivant(du_logement.id, BailTerminer(), acteur, session)
    elif par == "bailleur":
        acteur = location.bailleur
        terminer_bail(du_logement.id, BailTerminer(), acteur, session)
    else:
        location.louer(location.logement, locataire_nom="Nouveau")

    assert en_main(session, tc) == (True, du_parking.id, location.ancien.id)
    assert gestes_traces(session, tc)[1:] == [
        ("rendu", du_logement.id, None),
        ("remis", du_parking.id, acteur.id),
    ]
    #  Le badge du logement, lui, ne reste pas : au bailleur, ou au nouveau locataire.
    session.refresh(vigik)
    assert vigik.bail_id not in (du_logement.id, du_parking.id)
    assert vigik.chez_locataire is (par == "remplacement")


@pytest.mark.parametrize("avec_compte", [True, False], ids=["inscrit", "sans compte"])
@pytest.mark.parametrize("parking_loue_a_un_autre", [False, True])
def test_la_meme_personne_ressaisie_garde_tout(
    session, location, avec_compte, parking_loue_a_un_autre
):
    """Un renouvellement : personne n'est parti. La télécommande d'un parking qui n'a pas de bail
    à elle suit son nouveau bail du logement, au lieu de revenir au bailleur."""
    qui = {"locataire_id": location.ancien.id} if avec_compte else {"locataire_nom": "Mercier"}
    premier = location.louer(location.logement, **qui)
    if parking_loue_a_un_autre:
        location.louer(location.parking, locataire_nom="Voisin")
    tc = location.remettre(premier)

    second = location.louer(location.logement, **qui)

    assert en_main(session, tc) == (True, second.id, qui.get("locataire_id"))


@pytest.mark.parametrize("connu", [True, False], ids=["bailleur connu", "bailleur inconnu"])
@pytest.mark.parametrize("fini", ["parking", "logement"])
def test_un_badge_revient_au_bailleur_du_lot_qu_il_ouvre(session, location, fini, connu):
    """Le parking a été vendu : quel que soit le bail qui finit, l'ancien propriétaire, bailleur
    du logement, ne récupère pas la télécommande. Sans bailleur connu, rien ne change."""
    if fini == "parking":
        _, bail, tc = location.tout_louer()
    else:  # le parking n'a pas de bail à lui : la télécommande ne reste pas au locataire
        bail = location.louer(location.logement, locataire_id=location.ancien.id)
        tc = location.remettre(bail)
    _quitter_le_parking(session, location)
    attendu = location.bailleur
    if connu:
        attendu = compte(session, prefixe="acquereur", statut="copropriétaire_bailleur")
        rattacher_au_lot(session, attendu, location.parking, TypeLien.propriétaire)

    terminer_arrivant(bail.id, BailTerminer(), location.cs, session)

    assert en_main(session, tc) == (False, None, attendu.id)


def test_supprimer_un_bail_ne_rend_que_les_siens(session, location):
    """Un bail saisi par erreur : sa suppression ne déplace pas la télécommande de l'autre."""
    du_logement, du_parking, tc = location.tout_louer()
    supprimer_bail(du_parking.id, location.cs, session)
    assert en_main(session, tc) == (True, du_logement.id, location.ancien.id)


def test_meme_locataire(session, location):
    """Un compte, ou le même nom complet ; deux baux sans nom ne disent rien de personne."""

    def bail(**qui):
        b = LocationBail(lot_id=location.logement.id, **qui)
        session.add(b)
        session.flush()
        return b

    compte_, homonyme = location.ancien, compte(session, prefixe="homonyme", nom="Ancien")
    homonyme.prenom = compte_.prenom
    session.add(homonyme)
    saisi = {"locataire_nom": "ancien", "locataire_prenom": compte_.prenom}
    for un, autre, attendu in (
        ({"locataire_id": compte_.id}, {"locataire_id": compte_.id}, True),
        ({"locataire_id": compte_.id}, {"locataire_id": homonyme.id}, False),
        ({"locataire_id": compte_.id}, saisi, True),
        ({"locataire_nom": "Mercier"}, {"locataire_nom": "MERCIER"}, True),
        ({"locataire_nom": "Mercier"}, {"locataire_nom": "Durand"}, False),
        ({"locataire_nom": "Mercier"}, {}, False),
        ({}, {}, False),
    ):
        assert meme_locataire(session, bail(**un), bail(**autre)) is attendu, (un, autre)


def test_un_badge_perdu_ne_suit_pas(session, location):
    _, _, tc = location.tout_louer()
    tc.statut = StatutAcces.perdu
    session.add(tc)
    session.commit()

    location.louer(location.parking, locataire_nom="Nouveau")

    assert en_main(session, tc) == (False, None, location.bailleur.id)


@pytest.mark.parametrize("anonyme", [False, True], ids=["une autre personne", "baux sans nom"])
def test_le_badge_d_une_autre_personne_n_est_pas_touche(session, location, anonyme):
    """Le bailleur a confié la télécommande au locataire du logement, alors que le parking est
    loué à quelqu'un d'autre : la fin du bail du parking ne la lui retire pas."""
    du_logement = location.louer(location.logement, locataire_id=location.ancien.id)
    du_parking = location.louer(location.parking, locataire_nom="Voisin")
    tc = location.remettre(du_logement)
    porteur = location.ancien.id
    if anonyme:
        #  Deux baux dont personne n'a saisi le locataire ne sont pas la même personne.
        for id_ in (du_logement.id, du_parking.id):
            bail = session.get(LocationBail, id_)
            bail.locataire_id = bail.locataire_nom = None
            session.add(bail)
        tc.user_id = porteur = None
        session.add(tc)
        session.commit()

    location.louer(location.parking, locataire_nom="Nouveau")

    assert en_main(session, tc) == (True, du_logement.id, porteur)
    assert len(gestes_traces(session, tc)) == 1


def test_un_parking_libre_loue_a_un_autre_ne_reprend_rien(session, location):
    """Aucun bail du parking ne se termine : le locataire du logement garde ce qu'on lui a remis."""
    du_logement = location.louer(location.logement, locataire_id=location.ancien.id)
    tc = location.remettre(du_logement)
    location.louer(location.parking, locataire_nom="Nouveau")
    assert en_main(session, tc) == (True, du_logement.id, location.ancien.id)


def test_terminer_deux_fois_ne_reprend_pas_ce_qui_a_ete_remis_depuis(session, location):
    """Un écran resté ouvert termine une seconde fois l'ancien bail du parking."""
    du_logement = location.louer(location.logement, locataire_id=location.ancien.id)
    du_parking = location.louer(location.parking, locataire_id=location.ancien.id)
    terminer_arrivant(du_parking.id, BailTerminer(), location.cs, session)
    tc = location.remettre(du_logement)
    terminer_arrivant(du_parking.id, BailTerminer(), location.cs, session)
    assert en_main(session, tc) == (True, du_logement.id, location.ancien.id)


@pytest.mark.parametrize("inscrits", [0, 2], ids=["sans inscrit", "deux inscrits"])
def test_le_badge_d_un_lot_vendu_reste_a_son_lot(session, location, inscrits):
    """Le parking est vendu à des personnes sans compte, ou à deux copropriétaires : sans bailleur
    à désigner, la télécommande n'est dans la main de personne — et pas de celui qui a vendu."""
    bail = location.louer(location.logement, locataire_id=location.ancien.id)
    tc = location.remettre(bail)
    _quitter_le_parking(session, location)
    acheteurs = [compte(session, prefixe=f"acquereur{i}") for i in range(inscrits)]
    for acheteur in acheteurs:
        rattacher_au_lot(session, acheteur, location.parking, TypeLien.propriétaire)
    vente_enregistree(
        session, [location.parking], vendeurs=[location.bailleur], acheteurs=acheteurs
    )

    terminer_bail(bail.id, BailTerminer(), location.bailleur, session)

    assert en_main(session, tc) == (False, None, None)
    assert porteurs(session, tc) == {a.id for a in acheteurs}
