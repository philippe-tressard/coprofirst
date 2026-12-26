"""Enregistrer une vente et l'annuler (#4129) : ce qui suit le lot, ce qui reste à la personne."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.acces import RemiseAcces, Telecommande
from app.models.bailleur import GesteBail, LocationBail, RemiseObjet, StatutBail
from app.models.core import TypeLien
from app.models.delegations import Delegation, StatutDelegation
from app.models.documents import Document
from app.models.ventes import Vente
from app.routers.bailleur.acces import historique_des_acces
from app.routers.bailleur.historique import historique_du_bailleur
from app.schemas_ventes import VenteEnregistrement, VenteSaisie
from app.utils import horloge
from app.utils.vente_annulation import annuler, motif_de_refus
from app.utils.vente_avis import destinataires
from app.utils.vente_geste import enregistrer
from app.utils.vente_preparation import preparer
from app.utils.ventes import rattacher_acheteurs
from tests.aides_location import (
    arrivant_saisi,
    conseil,
    lot_neuf,
    rattacher_au_lot,
    refus_leve,
    vigik_du_lot,
)
from tests.aides_vente import (
    BAILLEUR,
    LOCATAIRE,
    RESIDENT,
    compte_de,
    liens_du_lot,
    saisie_de,
    vendre,
)

# ── Ce qui suit le lot ───────────────────────────────────────────────────────


@pytest.mark.parametrize("numero", ["112", "212"], ids=["une place", "une cave"])
def test_vendre_un_lot_seul_ne_touche_ni_aux_autres_lots_ni_au_compte(session, numero):
    logement, vendu = lot_neuf(session, "12"), lot_neuf(session, numero)
    vendeur, voisin = compte_de(session, "Ancien"), compte_de(session, "Nouveau")
    for lot in (logement, vendu):
        rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    vendre(session, [vendu], [vendeur], [voisin])
    assert liens_du_lot(session, logement) == {(vendeur.id, "propriétaire", True)}
    assert liens_du_lot(session, vendu) == {
        (vendeur.id, "propriétaire", False),
        (voisin.id, "propriétaire", True),
    }
    assert (vendeur.statut, vendeur.roles) == (RESIDENT, ["propriétaire", "résident"])


def test_le_bail_continue_avec_l_acheteur_sans_les_notes_du_vendeur(session):
    lot = lot_neuf(session, "12")
    vendeur, acheteur = (
        compte_de(session, "Ancien", BAILLEUR),
        compte_de(session, "Nouveau", BAILLEUR),
    )
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.notes = "ce que le vendeur s'était noté"
    bail.bailleur_id = vendeur.id
    objet = RemiseObjet(bail_id=bail.id, type="cle", libelle="Clé", notes="double chez lui")
    session.add_all([bail, objet])
    session.commit()
    vente = vendre(session, [lot], [vendeur], [acheteur])
    assert (bail.bailleur_id, bail.notes, objet.notes) == (acheteur.id, None, None)
    assert bail.locataire_nom == "Durand"
    #  Un seul instant : l'acheteur lit le geste de la vente, et rien de ce qui précède.
    gestes = [li.texte for li in historique_du_bailleur(bail.id, acheteur, session)]
    (trace,) = session.exec(select(GesteBail).where(GesteBail.geste == "vendu")).all()
    assert trace.le == vente.enregistree_le
    assert gestes == ["Lot vendu : le bail continue avec le nouveau copropriétaire"]


@pytest.mark.parametrize(("est_conseil", "lit"), [(False, ["rendu"]), (True, ["rendu", "remis"])])
def test_l_acheteur_ne_lit_pas_qui_a_remis_les_badges_avant_la_vente(session, est_conseil, lit):
    """La ligne dit son auteur : ce serait lui donner le nom du vendeur. Un acheteur du conseil
    la lit à ce titre."""
    lot = lot_neuf(session, "12")
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    roles = "propriétaire,conseil_syndical" if est_conseil else "propriétaire"
    acheteur = compte_de(session, "Nouveau", BAILLEUR, roles=roles)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    bail = session.get(LocationBail, arrivant_saisi(session, vendeur, lot).id)
    bail.bailleur_id = vendeur.id
    session.add(bail)
    session.commit()
    badge = vigik_du_lot(session, lot, "V-1")

    def noter(geste, par):
        session.add(
            RemiseAcces(
                bail_id=bail.id,
                type_acces="vigik",
                objet_id=badge.id,
                code="V-1",
                geste=geste,
                acteur_id=par.id,
            )
        )
        session.commit()

    noter("remis", vendeur)
    vendre(session, [lot], [vendeur], [acheteur])
    noter("rendu", acheteur)
    assert [r.geste for r in historique_des_acces(bail.id, acheteur, session)] == lit


def test_acheteur_sans_compte_le_bail_attend_puis_revient_a_celui_que_le_conseil_a_designe(session):
    lot = lot_neuf(session, "12")
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.bailleur_id = vendeur.id
    session.add(bail)
    session.commit()
    acheteurs = [("Nouveau", "Zoé"), ("Martin", "Alix")]
    vente = vendre(session, [lot], [vendeur], acheteurs, bailleur=1)
    assert bail.bailleur_id is None
    zoe = compte_de(session, "Nouveau", BAILLEUR, prenom="Zoé")
    alix = compte_de(session, "Martin", BAILLEUR, prenom="Alix")
    assert rattacher_acheteurs(session) == 2
    session.commit()
    assert bail.bailleur_id == alix.id
    #  Inscrits depuis, leurs liens s'annulent aussi.
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, conseil(session))
    session.commit()
    assert liens_du_lot(session, lot) == {(vendeur.id, "bailleur", True)}
    assert bail.bailleur_id == vendeur.id
    assert zoe.actif


def test_un_coproprietaire_reste_garde_son_bail_et_sa_part(session):
    lot = lot_neuf(session, "12")
    reste, part, acheteur = (
        compte_de(session, nom, BAILLEUR) for nom in ("Ancien", "Martin", "Nouveau")
    )
    for u in (reste, part):
        rattacher_au_lot(session, u, lot, TypeLien.bailleur)
    bail = session.get(LocationBail, arrivant_saisi(session, reste, lot).id)
    bail.bailleur_id = reste.id
    session.add(bail)
    session.commit()
    vendre(session, [lot], [part], [acheteur])
    assert bail.bailleur_id == reste.id
    assert (reste.id, "bailleur", True) in liens_du_lot(session, lot)
    assert (part.id, "bailleur", False) in liens_du_lot(session, lot)


# ── Les badges ───────────────────────────────────────────────────────────────


def test_le_badge_reste_au_lot_et_se_reprend_au_vendeur_celui_d_ailleurs_se_demande(session):
    vendu, garde = lot_neuf(session, "112"), lot_neuf(session, "12")
    vendeur, acheteur = compte_de(session, "Ancien"), compte_de(session, "Nouveau")
    for lot in (vendu, garde):
        rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    du_lot = vigik_du_lot(session, vendu, "V-1", user_id=vendeur.id)
    du_reste = vigik_du_lot(session, garde, "V-2", user_id=vendeur.id)
    sans_lot = Telecommande(code="T-1", user_id=vendeur.id)
    session.add(sans_lot)
    session.commit()
    saisie = saisie_de([vendu], [vendeur], [acheteur])
    plan = preparer(session, VenteSaisie(**saisie))
    assert [(cle, o.id) for cle, o, _ in plan.sans_reponse] == [("telecommande", sans_lot.id)]
    refus = refus_leve(
        lambda: enregistrer(
            session, VenteEnregistrement(**saisie, empreinte=plan.empreinte), conseil(session)
        )
    )
    assert refus[0] == 422
    reponse = [{"type_acces": "telecommande", "objet_id": sans_lot.id, "rendu": True}]
    vendre(session, [vendu], [vendeur], [acheteur], badges=reponse)
    assert (du_lot.user_id, du_lot.lot_id) == (None, vendu.id)
    assert (du_reste.user_id, sans_lot.user_id) == (vendeur.id, None)


# ── Ce que devient le vendeur ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("devenir", "statut", "roles"),
    [
        ("parti", LOCATAIRE, ["conseil_syndical", "résident"]),
        ("garde", RESIDENT, ["conseil_syndical", "propriétaire", "résident"]),
    ],
)
def test_sans_plus_aucun_lot_le_vendeur_n_est_plus_coproprietaire(session, devenir, statut, roles):
    """Son rôle au conseil, donné à la main, ne tombe pas : l'aperçu le dit."""
    lot = lot_neuf(session, "12")
    vendeur = compte_de(session, "Ancien", roles="conseil_syndical,propriétaire,résident")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    proche = compte_de(session, "Second")
    aide = Delegation(mandant_id=vendeur.id, aidant_id=proche.id, statut=StatutDelegation.active)
    session.add(aide)
    session.commit()
    choix = [{"compte_id": vendeur.id, "devenir": devenir}]
    vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")], devenirs=choix)
    assert (aide.statut == StatutDelegation.active) is (devenir == "garde")
    assert (vendeur.statut, sorted(vendeur.roles)) == (statut, roles)


def test_le_vendeur_qui_reste_locataire_garde_le_lot_et_ses_badges(session):
    lot = lot_neuf(session, "12")
    vendeur, acheteur = compte_de(session, "Ancien"), compte_de(session, "Nouveau", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    badge = vigik_du_lot(session, lot, "V-1", user_id=vendeur.id)
    choix = [{"compte_id": vendeur.id, "devenir": "locataire"}]
    #  Prévenu une fois, et comme vendeur : il est aussi le locataire du lot.
    plan = preparer(session, VenteSaisie(**saisie_de([lot], [vendeur], [acheteur], devenirs=choix)))
    vendre(session, [lot], [vendeur], [acheteur], devenirs=choix)
    assert liens_du_lot(session, lot) == {
        (vendeur.id, "locataire", True),
        (acheteur.id, "bailleur", True),
    }
    assert (vendeur.statut, badge.user_id) == (LOCATAIRE, vendeur.id)
    assert [(c.id, role) for c, role in destinataires(session, plan)] == [
        (vendeur.id, "vendeur_locataire"),
        (acheteur.id, "acheteur"),
    ]


def test_le_locataire_qui_achete_devient_coproprietaire_une_fois_son_bail_termine(session):
    lot = lot_neuf(session, "12")
    vendeur, locataire = (
        compte_de(session, "Ancien", BAILLEUR),
        compte_de(session, "Durand", LOCATAIRE),
    )
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    rattacher_au_lot(session, locataire, lot, TypeLien.locataire)
    bail = LocationBail(
        lot_id=lot.id,
        bailleur_id=vendeur.id,
        locataire_id=locataire.id,
        date_entree=horloge.aujourd_hui() - timedelta(days=90),
    )
    session.add(bail)
    session.commit()
    plan = preparer(session, VenteSaisie(**saisie_de([lot], [vendeur], [locataire])))
    assert any("terminez d'abord son bail" in b for b in plan.blocages)
    bail.statut = StatutBail.termine
    session.add(bail)
    session.commit()
    vendre(session, [lot], [vendeur], [locataire])
    assert locataire.statut == RESIDENT
    assert (locataire.id, "propriétaire", True) in liens_du_lot(session, lot)
    assert bail.bailleur_id == vendeur.id  # un bail terminé reste à qui l'avait signé


# ── Ce qui empêche ───────────────────────────────────────────────────────────


def test_ce_qui_empeche_la_vente_se_lit_avant(session):
    lot = lot_neuf(session, "12")
    vendeur, co = compte_de(session, "Ancien"), compte_de(session, "Martin")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    session.add(Document(titre="Acte", perimetre="lot", lot_id=lot.id, fichier_nom="a.pdf"))
    session.commit()
    demain = horloge.aujourd_hui() + timedelta(days=1)
    blocages = " ".join(
        preparer(
            session, VenteSaisie(**saisie_de([lot], [], [vendeur], date_vente=demain))
        ).blocages
        + preparer(session, VenteSaisie(**saisie_de([lot], [vendeur], [vendeur]))).blocages
    )
    for morceau in ("le jour de la signature", "Cochez qui vend", "« Acte »", "vendre et acheter"):
        assert morceau in blocages
    code, _ = refus_leve(
        lambda: preparer(session, VenteSaisie(**saisie_de([lot], [co], [("Nouveau", "Zoé")])))
    )
    assert code == 422


def test_un_lot_change_depuis_le_recapitulatif_refuse_l_enregistrement(session):
    lot = lot_neuf(session, "12")
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    saisie = saisie_de([lot], [vendeur], [("Nouveau", "Zoé")])
    empreinte = preparer(session, VenteSaisie(**saisie)).empreinte
    arrivant_saisi(session, vendeur, lot)
    refus = refus_leve(
        lambda: enregistrer(
            session, VenteEnregistrement(**saisie, empreinte=empreinte), conseil(session)
        )
    )
    assert refus[0] == 409 and "a changé" in refus[1]
    session.rollback()
    assert session.exec(select(Vente)).all() == []
