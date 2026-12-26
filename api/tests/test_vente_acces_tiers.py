"""Ce que la vente retire à ceux qui avaient le lot POUR le vendeur, et ce que l'acheteur ne lit
pas (#4129).

Chaque cas vient de la relecture de la politique acceptée : la phrase était vraie dans le cas
simple, fausse dans celui-ci.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.acces import PersonneExterieure
from app.models.bailleur import GesteBail, NatureGeste
from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot
from app.models.delegations import Delegation, StatutDelegation
from app.models.ventes import VentePartie
from app.routers.bailleur.historique import historique_du_bailleur
from app.schemas_ventes import VenteSaisie
from app.utils import horloge, taches
from app.utils.acces_personne_exterieure import PersonneExterieureBody, remettre
from app.utils.historique_bail import tracer
from app.utils.purge_ventes import ID_TACHE, effacer_les_ventes_echues
from app.utils.retour_lot import gestes_sans_bail
from app.utils.vente_acheteurs import acheteurs_sans_compte, confirmer_l_acheteur
from app.utils.vente_annulation import annuler, motif_de_refus
from app.utils.vente_apercu import dire
from app.utils.vente_fiche import lots_a_vendre
from app.utils.vente_preparation import preparer
from tests.aides_location import conseil, lot_neuf, rattacher_au_lot, vigik_du_lot
from tests.aides_vente import (
    BAILLEUR,
    compte_de,
    liens_du_lot,
    lot_loue,
    releve_de_la_base,
    saisie_de,
    vendre,
)

GESTIONNAIRE, AIDANT = StatutUtilisateur.mandataire, StatutUtilisateur.aidant


@pytest.fixture()
def lot(session):
    return lot_neuf(session, "12")


@pytest.fixture()
def vendeur(session, lot):
    compte = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, compte, lot, TypeLien.bailleur)
    return compte


def _tiers(session, lot, statut, lien, **champs):
    tiers = compte_de(session, "Agence", statut, **champs)
    rattacher_au_lot(session, tiers, lot, lien)
    return tiers


# ── Qui gérait ou aidait pour le vendeur ─────────────────────────────────────


@pytest.mark.parametrize(
    ("statut", "lien"),
    [
        (GESTIONNAIRE, TypeLien.mandataire),
        (GESTIONNAIRE, TypeLien.bailleur),
        (AIDANT, TypeLien.propriétaire),
    ],
    ids=["gestionnaire", "gestionnaire au lien recopié", "aidant au lien recopié"],
)
def test_son_acces_au_lot_finit_sans_mandat_enregistre_et_revient_a_l_annulation(
    session, lot, vendeur, statut, lien
):
    tiers, acheteur = _tiers(session, lot, statut, lien), compte_de(session, "Nouveau")
    acteur = conseil(session)
    assert session.exec(select(Mandat)).all() == []
    (propose,) = lots_a_vendre(session, lot)
    assert [v.compte_id for v in propose.coproprietaires] == [vendeur.id], "il ne vend pas"
    avant = releve_de_la_base(session)
    recit = dire(session, preparer(session, VenteSaisie(**saisie_de([lot], [vendeur], [acheteur]))))
    assert any("gérait ou aidait pour le vendeur" in p for p in recit.changements)
    assert recit.pret
    vente = vendre(session, [lot], [vendeur], [acheteur], acteur=acteur)
    assert (tiers.id, lien.value, False) in liens_du_lot(session, lot)
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


@pytest.mark.parametrize("lie_par", ["rien", "mandat", "delegation", "inscription"])
def test_a_la_vente_d_une_part_seul_celui_du_vendeur_perd_son_acces(session, lot, vendeur, lie_par):
    rattacher_au_lot(session, compte_de(session, "Martin", BAILLEUR), lot, TypeLien.bailleur)
    dite = {"nom_aide": "ANCIEN", "prenom_aide": vendeur.prenom} if lie_par == "inscription" else {}
    tiers = _tiers(session, lot, GESTIONNAIRE, TypeLien.mandataire, **dite)
    if lie_par == "mandat":
        jour = horloge.aujourd_hui()
        session.add(
            Mandat(bailleur_id=vendeur.id, mandataire_id=tiers.id, lot_id=lot.id, date_debut=jour)
        )
    if lie_par == "delegation":
        active = StatutDelegation.active
        session.add(Delegation(mandant_id=vendeur.id, aidant_id=tiers.id, statut=active))
    session.commit()
    vendre(session, [lot], [vendeur], [compte_de(session, "Nouveau")])
    assert (tiers.id, "mandataire", lie_par == "rien") in liens_du_lot(session, lot)


def test_le_gestionnaire_qui_achete_garde_le_lot_et_l_annulation_lui_rend_son_lien(session, lot):
    """Un compte de copropriétaire peut gérer le lot d'un autre, puis l'acheter."""
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    acheteur = _tiers(session, lot, BAILLEUR, TypeLien.mandataire)
    vente = vendre(session, [lot], [vendeur], [acheteur])
    assert (acheteur.id, "bailleur", True) in liens_du_lot(session, lot)
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, conseil(session))
    session.commit()
    assert (acheteur.id, "mandataire", True) in liens_du_lot(session, lot)


def test_au_bout_de_deux_ans_le_lien_eteint_de_l_aidant_s_efface_celui_du_vendeur_reste(
    session, lot, vendeur
):
    aidant = _tiers(session, lot, AIDANT, TypeLien.bailleur)
    acheteur = compte_de(session, "Nouveau")
    vendre(session, [lot], [vendeur], [acheteur])
    effacer_les_ventes_echues(session)
    assert aidant.id in {u for u, _, _ in liens_du_lot(session, lot)}, "elle s'annule encore"
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert {u for u, _, _ in liens_du_lot(session, lot)} == {vendeur.id, acheteur.id}


# ── Le badge confié à une personne sans compte ───────────────────────────────


def _confier(session, lot):
    badge = vigik_du_lot(session, lot, "V-9")
    qui = PersonneExterieureBody(fonction="infirmière", nom="Mme Dupont", telephone="0100000000")
    remettre(session, badge, qui)
    session.commit()
    return badge


def test_le_badge_confie_par_le_vendeur_se_reprend_et_sa_fiche_s_efface(session, lot, vendeur):
    badge, acheteur = _confier(session, lot), compte_de(session, "Nouveau")
    recit = dire(session, preparer(session, VenteSaisie(**saisie_de([lot], [vendeur], [acheteur]))))
    assert "Vigik V-9, en main de Mme Dupont (infirmière)" in recit.a_reprendre
    assert any("ne reviennent pas si la vente est annulée" in p for p in recit.changements)
    vente = vendre(session, [lot], [vendeur], [acheteur])
    assert badge.personne_exterieure_id is None
    assert session.exec(select(PersonneExterieure)).all() == []
    annuler(session, vente, conseil(session))
    session.commit()
    assert (badge.lot_id, badge.user_id) == (lot.id, None)


@pytest.mark.parametrize("garde", ["une part", "le vendeur locataire"])
def test_le_badge_confie_reste_quand_quelqu_un_reste_dans_le_lot(session, lot, vendeur, garde):
    badge, champs = _confier(session, lot), {}
    if garde == "une part":
        rattacher_au_lot(session, compte_de(session, "Martin", BAILLEUR), lot, TypeLien.bailleur)
    else:
        champs = {"devenirs": [{"compte_id": vendeur.id, "devenir": "locataire"}]}
    vendre(session, [lot], [vendeur], [compte_de(session, "Nouveau")], **champs)
    assert badge.personne_exterieure_id is not None


# ── Ce qui s'est passé avant la vente ────────────────────────────────────────


def test_a_la_vente_d_une_part_l_acheteur_ne_lit_aucun_geste_sans_bail_d_avant(
    session, lot, vendeur
):
    reste, acheteur = compte_de(session, "Martin", BAILLEUR), compte_de(session, "Nouveau")
    rattacher_au_lot(session, reste, lot, TypeLien.bailleur)

    def noter(par, commentaire):
        session.add(
            GesteBail(
                lot_id=lot.id,
                bailleur_id=par.id,
                acteur_id=par.id,
                geste=NatureGeste.retire.value,
                commentaire=commentaire,
                le=horloge.maintenant(),
            )
        )
        session.commit()

    def lus(lecteur):
        faits = gestes_sans_bail(session, lot_ids=[lot.id], lecteur_id=lecteur.id)
        return {g.commentaire for g in faits}

    noter(reste, "avant")
    vendre(session, [lot], [vendeur], [acheteur])
    assert (lus(reste), lus(acheteur)) == ({"avant"}, set())
    noter(reste, "après")
    assert (lus(reste), lus(acheteur)) == ({"avant", "après"}, {"après"})


def test_le_vendeur_qui_rachete_apres_un_acheteur_sans_compte_ne_lit_que_son_second_temps(
    session, lot, vendeur
):
    session.delete(session.exec(select(UserLot).where(UserLot.user_id == vendeur.id)).one())
    session.commit()
    bail = lot_loue(session, lot, vendeur)
    tracer(session, bail, NatureGeste.corrige, vendeur.id)
    vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")])
    vendre(session, [lot], [], [vendeur])
    lus = [x.texte for x in historique_du_bailleur(bail.id, vendeur, session)]
    assert len(lus) == 1 and "corrigé" not in lus[0]


def test_la_reprise_confirmee_par_le_conseil_est_signee_du_conseil(session, lot):
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    lot_loue(session, lot, vendeur)
    vente = vendre(session, [lot], [vendeur], [("SCI Les Tilleuls", None)])
    acteur, gerant = conseil(session), compte_de(session, "Nouveau", BAILLEUR)
    (partie,) = acheteurs_sans_compte(session, vente.id)
    confirmer_l_acheteur(session, vente, partie.id, gerant, acteur)
    session.commit()
    repris = select(GesteBail).where(GesteBail.geste == NatureGeste.bailleur_inscrit.value)
    assert session.exec(repris).one().acteur_id == acteur.id


@pytest.mark.parametrize("loue", [False, True])
def test_le_bailleur_n_est_designe_que_si_le_lot_est_loue(session, loue):
    lot, vendeur = lot_neuf(session, "14"), compte_de(session, "Ancien", BAILLEUR)
    if loue:
        lot_loue(session, lot, vendeur)
    else:
        rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    vendre(session, [lot], [vendeur], [compte_de(session, "Nouveau")])
    achete = select(VentePartie).where(VentePartie.role == "acheteur")
    assert session.exec(achete).one().bailleur is loue


def test_l_effacement_des_ventes_est_une_tache_de_chaque_nuit():
    assert ID_TACHE in taches.TACHES_PERMANENTES
