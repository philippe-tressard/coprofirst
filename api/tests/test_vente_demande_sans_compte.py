"""Un lot se vend : la demande de badge de son propriétaire SANS compte (#4404).

Elle suit le sort de celle d'un compte : le récapitulatif la montre, la vente la refuse,
l'annulation la rend. Reste en attente celle qui n'est pas au vendeur — le locataire du lot,
l'acheteur que le fichier nomme déjà — et celle dont le badge est posé.
"""

from __future__ import annotations

import pytest

from app.models.core import LotImport, StatutLotImport, TypeLien
from app.models.demandes_acces import EtapeDemandeAcces
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import VenteEffet
from app.schemas_ventes import VenteSaisie
from app.utils.demandes_acces import etapes
from app.utils.vente_annulation import annuler, motif_de_refus
from app.utils.vente_apercu import dire
from app.utils.vente_geste import MOTIF_COMMANDE
from app.utils.vente_preparation import preparer
from tests.aides_location import arrivant_saisi, conseil, rattacher_au_lot
from tests.aides_vente import (
    compte_de,
    lot_fixture,  # noqa: F401 — fixture
    releve_de_la_base,
    saisie_de,
    vendre,
)

DITE = "La demande de badge de Paul RENARD, en attente, est refusée."


@pytest.fixture(name="demande")
def demande_fixture(session, lot):
    """Le fichier du syndic donne ce lot à Paul RENARD, qui n'a pas de compte."""
    session.add(
        LotImport(
            numero=lot.numero,
            type_raw="AP",
            nom_coproprietaire="RENARD Paul",
            lot_id=lot.id,
            statut=StatutLotImport.resolu,
        )
    )
    demande = CommandeAcces(demandeur_nom="Paul RENARD", lot_id=lot.id, type="vigik")
    session.add(demande)
    session.commit()
    return demande


def _changements(session, lot, vendeurs, acheteurs) -> list[str]:
    plan = preparer(session, VenteSaisie(**saisie_de([lot], vendeurs, acheteurs)))
    return dire(session, plan).changements


def test_la_vente_montre_et_refuse_la_demande_du_vendeur_sans_compte(session, lot, demande):
    acheteur, acteur = compte_de(session, "Nouveau"), conseil(session)
    assert DITE in _changements(session, lot, [], [acheteur])
    avant = releve_de_la_base(session)

    vente = vendre(session, [lot], [], [acheteur], acteur=acteur)
    assert (demande.statut, demande.motif_refus) == (StatutCommande.refusee, MOTIF_COMMANDE)
    assert (demande.demandeur_nom, demande.user_id) == ("Paul RENARD", None)

    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


@pytest.mark.parametrize("acheteur", [("Renard", "Marie"), ("Paul", "Sophie"), ("Renard", "")])
def test_l_acheteur_du_meme_nom_de_famille_n_est_pas_le_demandeur(session, lot, demande, acheteur):
    """Il vend à sa fille, ou à quelqu'un dont le nom est son prénom : la demande reste la sienne."""
    nom, prenom = acheteur
    assert DITE in _changements(session, lot, [], [compte_de(session, nom, prenom=prenom)])


def test_la_demande_de_la_societe_acheteuse_reste_en_attente(session, lot, demande):
    demande.demandeur_nom = "SCI LES LILAS"
    session.add(demande)
    session.commit()
    for acheteur in (("SCI Les Lilas", None), ("Renard", "Paul")):
        refusee = any(
            "SCI LES LILAS, en attente" in c for c in _changements(session, lot, [], [acheteur])
        )
        assert refusee is (acheteur[1] is not None)


def test_la_demande_effacee_depuis_n_empeche_pas_d_annuler_la_vente(session, lot, demande):
    """Effacée à la demande de la personne, ou un an après : il n'y a plus rien à rendre."""
    acteur = conseil(session)
    vente = vendre(session, [lot], [], [compte_de(session, "Nouveau")], acteur=acteur)
    session.delete(demande)
    session.commit()
    session.expire_all()
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, acteur)
    session.commit()
    assert session.query(VenteEffet).count() == 0


def _du_locataire(session, lot, demande):
    demande.bail_id = arrivant_saisi(session, conseil(session), lot).id
    return [compte_de(session, "Nouveau")]


def _badge_pose(session, lot, demande):
    session.add(EtapeDemandeAcces(commande_id=demande.id, etape=etapes.AFFECTATION))
    return [compte_de(session, "Nouveau")]


def _un_inscrit_reste(session, lot, demande):
    rattacher_au_lot(session, compte_de(session, "Second"), lot, TypeLien.propriétaire)
    return [compte_de(session, "Nouveau")]


def _de_l_acheteur_inscrit(session, lot, demande):
    return [compte_de(session, "Renard", prenom="Paul")]


def _de_l_acheteur_sans_compte(session, lot, demande):
    return [("Renard", "Paul")]


@pytest.mark.parametrize(
    "cas",
    [
        _du_locataire,
        _badge_pose,
        _un_inscrit_reste,
        _de_l_acheteur_inscrit,
        _de_l_acheteur_sans_compte,
    ],
)
def test_la_demande_qui_n_est_pas_au_vendeur_reste_en_attente(session, lot, demande, cas):
    acheteurs = cas(session, lot, demande)
    session.add(demande)
    session.commit()
    assert DITE not in _changements(session, lot, [], acheteurs)
    vendre(session, [lot], [], acheteurs)
    assert demande.statut == StatutCommande.en_attente
