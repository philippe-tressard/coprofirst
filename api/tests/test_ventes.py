"""Ce que l'application lit d'une vente enregistrée, et ce qu'elle en efface (#4129).

Le geste qui l'enregistre vient avec son écran ; ici, les règles qui s'en servent.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import delete
from sqlmodel import select

from app.models.bailleur import LocationBail
from app.models.core import Lot, LotImport, StatutUtilisateur, TypeLien, UserLot
from app.models.ventes import Vente, VenteLot, VentePartie
from app.routers.bailleur.acces import TransfertAccesIn, transferer_acces
from app.routers.bailleur.baux import modifier_bail, supprimer_bail
from app.routers.bailleur.commun import BailUpdate
from app.routers.bailleur.historique import (
    historique_du_bailleur,
    historique_pour_le_conseil,
    mes_baux_supprimes,
)
from app.utils import horloge
from app.utils.conservation_donnees import purger
from app.utils.lots_rattaches import lots_du_compte
from app.utils.resolution_lots import resoudre_imports
from app.utils.suppression_compte import supprimer_compte
from app.utils.vente_depuis_fichier import lecteur_des_perimees
from app.utils.vente_acheteurs import rattacher_acheteurs
from app.utils.ventes import CADENCE_PURGE_JOURS, CONSERVATION_VENTES_JOURS
from tests.aides_base import compte
from tests.aides_location import (
    arrivant_saisi,
    conseil,
    lot_neuf,
    rattacher_au_lot,
    vigik_du_lot,
)
from tests.aides_vente import vente_enregistree

JOUR = timedelta(days=1)


def _ligne(session, lot, nom, importe_le) -> LotImport:
    ligne = LotImport(
        numero=lot.numero,
        type_raw="T3",
        etage_raw="2",
        no_coproprietaire=f"N{lot.numero}",
        nom_coproprietaire=nom,
        lot_id=lot.id,
    )
    ligne.importe_le = importe_le
    session.add(ligne)
    session.commit()
    return ligne


# ── Le nom du fichier ────────────────────────────────────────────────────────


@pytest.mark.parametrize("importe", [-JOUR, JOUR], ids=["avant la vente", "après"])
@pytest.mark.parametrize(
    ("au_fichier", "perimee"),
    [
        ("ANCIEN Luc", True),
        ("NOUVEAU Zoé", False),
        ("ANCIEN Luc ; NOUVEAU Zoé", False),
    ],
)
def test_acheteur_sans_compte_le_nom_du_vendeur_ne_vaut_plus(session, au_fichier, perimee, importe):
    """Sans compte à qui comparer, seule la vente le dit — et le fichier suivant du syndic peut
    encore porter l'ancien nom."""
    lot, vendeur = lot_neuf(session, "12"), compte(session, nom="Ancien", prenom="Luc")
    vente = vente_enregistree(session, [lot], vendeurs=[vendeur], sans_compte=[("Nouveau", "Zoé")])
    ligne = _ligne(session, lot, au_fichier, vente.enregistree_le + importe)
    assert lecteur_des_perimees(session)(ligne) is perimee


def test_un_fichier_plus_recent_que_la_vente_nomme_peut_etre_l_acheteur_suivant(session):
    lot, vendeur = lot_neuf(session, "12"), compte(session, nom="Ancien", prenom="Luc")
    vente = vente_enregistree(session, [lot], vendeurs=[vendeur], sans_compte=[("Nouveau", "Zoé")])
    ligne = _ligne(session, lot, "MARTIN Alix", vente.enregistree_le + JOUR)
    assert not lecteur_des_perimees(session)(ligne)


def test_la_vente_d_une_part_laisse_le_nom_de_qui_reste(session):
    lot = lot_neuf(session, "12")
    reste, part = compte(session, nom="Ancien"), compte(session, nom="Martin")
    rattacher_au_lot(session, reste, lot, TypeLien.propriétaire)
    vente_enregistree(session, [lot], vendeurs=[part], sans_compte=[("Nouveau", "Zoé")])
    ligne = _ligne(session, lot, "ANCIEN ; MARTIN", horloge.maintenant() - JOUR)
    assert not lecteur_des_perimees(session)(ligne)


def test_seuls_les_lots_vendus_changent_de_nom_et_une_vente_annulee_ne_compte_pas(session):
    place, logement = lot_neuf(session, "112"), lot_neuf(session, "12")
    vente = vente_enregistree(session, [place], sans_compte=[("Nouveau", "Zoé")])
    lignes = [
        _ligne(session, lot, "ANCIEN Luc", horloge.maintenant() - JOUR) for lot in (place, logement)
    ]
    assert [lecteur_des_perimees(session)(li) for li in lignes] == [True, False]
    vente.annulee_le = horloge.maintenant()
    session.add(vente)
    session.commit()
    assert not lecteur_des_perimees(session)(lignes[0])


# ── L'acheteur s'inscrit ─────────────────────────────────────────────────────


def _liens(session, lot) -> list[tuple]:
    return [
        (ul.user_id, ul.type_lien, ul.actif)
        for ul in session.exec(select(UserLot).where(UserLot.lot_id == lot.id).order_by(UserLot.id))
    ]


def test_inscrit_l_acheteur_recoit_ses_lots_et_le_bail_et_son_nom_s_efface(session):
    lots = [lot_neuf(session, "12"), lot_neuf(session, "112")]
    servi = arrivant_saisi(session, conseil(session), lots[0])
    vente = vente_enregistree(session, lots, sans_compte=[("Nouveau", "Zoé")])
    acheteur = compte(
        session, nom="NOUVEAU", prenom="Zoe", statut=StatutUtilisateur.copropriétaire_bailleur
    )
    resoudre_imports(session, pour_user=acheteur)
    session.commit()
    for lot in lots:
        assert _liens(session, lot) == [(acheteur.id, TypeLien.bailleur, True)]
    assert session.get(LocationBail, servi.id).bailleur_id == acheteur.id
    (partie,) = session.exec(select(VentePartie).where(VentePartie.vente_id == vente.id)).all()
    assert (partie.compte_id, partie.nom, partie.prenom) == (acheteur.id, None, None)
    assert rattacher_acheteurs(session) == 0


def test_ni_un_homonyme_deja_inscrit_ni_une_societe_declaree_ne_recoit_le_lot(session):
    """Le père déjà inscrit n'est pas le fils qui achète, et n'empêche pas de le reconnaître."""
    lot, autre = lot_neuf(session, "12"), lot_neuf(session, "112")
    compte(session, nom="Nouveau", prenom="Zoé")
    vente_enregistree(session, [lot], sans_compte=[("Nouveau", "Zoé")])
    vente_enregistree(session, [autre], sans_compte=[("Durand", None)])
    compte(session, nom="Martin", societe="DURAND")
    compte(session, nom="Durand", prenom="")
    assert rattacher_acheteurs(session) == 0
    acheteur = compte(session, nom="Nouveau", prenom="Zoé")
    assert rattacher_acheteurs(session) == 1
    assert _liens(session, lot) == [(acheteur.id, TypeLien.propriétaire, True)]
    assert _liens(session, autre) == []


@pytest.mark.parametrize(
    "inscrits",
    [
        [{"nom": "Nouveau", "prenom": "Paul"}],
        [{"nom": "Nouveau", "prenom": "Zoé"}, {"nom": "Nouveau", "prenom": "Zoé"}],
        [{"nom": "Nouveau", "prenom": "Zoé", "actif": False}],
    ],
    ids=["un parent", "deux homonymes", "un compte pas encore validé"],
)
def test_au_moindre_doute_personne_ne_recoit_le_lot(session, inscrits):
    lot = lot_neuf(session, "12")
    vente_enregistree(session, [lot], sans_compte=[("Nouveau", "Zoé")])
    for champs in inscrits:
        compte(session, **champs)
    assert rattacher_acheteurs(session) == 0
    assert _liens(session, lot) == []


def test_l_acheteur_deja_lie_au_lot_comme_locataire_en_devient_coproprietaire(session):
    lot = lot_neuf(session, "12")
    vente_enregistree(session, [lot], sans_compte=[("Nouveau", "Zoé")])
    locataire = compte(session, nom="Nouveau", prenom="Zoé")
    rattacher_au_lot(session, locataire, lot, TypeLien.locataire, actif=False)
    rattacher_acheteurs(session)
    session.commit()
    assert _liens(session, lot) == [(locataire.id, TypeLien.propriétaire, True)]


def test_le_lot_revendu_ou_la_vente_annulee_ne_rattache_plus_le_premier_acheteur(session):
    revendu, garde, rendu = (lot_neuf(session, n) for n in ("12", "112", "212"))
    vente_enregistree(session, [revendu, garde], sans_compte=[("Nouveau", "Zoé")])
    vente_enregistree(session, [revendu], sans_compte=[("Martin", "Alix")])
    annulee = vente_enregistree(session, [rendu], sans_compte=[("Nouveau", "Zoé")])
    annulee.annulee_le = horloge.maintenant()
    session.add(annulee)
    premier = compte(session, nom="Nouveau", prenom="Zoé")
    rattacher_acheteurs(session)
    session.commit()
    assert [lot.id for lot in lots_du_compte(session, premier.id)] == [garde.id]


# ── L'historique du bail en cours ────────────────────────────────────────────


def _noter(session, bail, auteur, notes) -> None:
    modifier_bail(session, bail, BailUpdate(notes=notes), auteur)
    session.commit()


def _bail_vendu(session, vendeur, acheteur):
    """Un bail corrigé par le vendeur, puis vendu : l'acheteur en est le bailleur."""
    lot = lot_neuf(session, "12")
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    cs = conseil(session)
    bail = session.get(LocationBail, arrivant_saisi(session, cs, lot).id)
    _noter(session, bail, vendeur, "en retard de loyer")
    badge = vigik_du_lot(session, lot, "S-12")
    transferer_acces(bail.id, TransfertAccesIn(vigik_ids=[badge.id]), vendeur, session)
    vente_enregistree(session, [lot], vendeurs=[vendeur], acheteurs=[acheteur])
    return cs, bail


def _textes(lignes) -> list[str]:
    return [x.texte for x in lignes]


def test_l_acheteur_lit_ce_qui_suit_la_vente_le_conseil_tout(session):
    vendeur = compte(session, nom="Ancien", statut="copropriétaire_bailleur")
    acheteur = compte(session, nom="Nouveau", statut="copropriétaire_bailleur")
    cs, bail = _bail_vendu(session, vendeur, acheteur)
    bail.bailleur_id = acheteur.id
    session.add(bail)
    session.commit()
    assert historique_du_bailleur(bail.id, acheteur, session) == []
    assert _textes(historique_pour_le_conseil(bail.id, cs, session)) == [
        "Vigik S-12 : remis au locataire",
        "Bail corrigé",
        "Bail enregistré",
    ]
    assert len(historique_du_bailleur(bail.id, cs, session)) == 3
    _noter(session, bail, acheteur, "à revoir")
    assert _textes(historique_du_bailleur(bail.id, acheteur, session)) == ["Bail corrigé"]
    #  Supprimé par le conseil, l'acheteur n'en lit pas plus.
    supprimer_bail(bail.id, cs, session)
    (supprime,) = mes_baux_supprimes(acheteur, session)
    assert _textes(supprime.historique) == [
        "Bail supprimé",
        "Vigik S-12 : rendu",
        "Bail corrigé",
    ]


def test_apres_la_vente_d_une_part_le_bailleur_reste_garde_son_historique(session):
    bailleur = compte(session, nom="Ancien", statut="copropriétaire_bailleur")
    _cs, bail = _bail_vendu(session, bailleur, compte(session, nom="Nouveau"))
    assert len(historique_du_bailleur(bail.id, bailleur, session)) == 3


def test_une_seconde_vente_ne_rouvre_pas_au_premier_acheteur_ce_qui_precede_la_sienne(session):
    """L'acheteur vend une part à son tour : il garde son temps à lui, le vendeur parti le sien."""
    vendeur = compte(session, nom="Ancien", statut="copropriétaire_bailleur")
    acheteur = compte(session, nom="Nouveau", statut="copropriétaire_bailleur")
    _cs, bail = _bail_vendu(session, vendeur, acheteur)
    bail.bailleur_id = acheteur.id
    _noter(session, bail, acheteur, "à revoir")
    lot = session.get(Lot, bail.lot_id)
    vente_enregistree(session, [lot], vendeurs=[acheteur], sans_compte=[("Martin", "Alix")])
    assert _textes(historique_du_bailleur(bail.id, acheteur, session)) == ["Bail corrigé"]
    #  Au bout de deux ans la vente n'a plus de noms : la borne tient encore.
    session.execute(delete(VentePartie))
    assert _textes(historique_du_bailleur(bail.id, acheteur, session)) == ["Bail corrigé"]
    #  Le vendeur rachète : ce que l'acheteur a fait entre-temps n'est pas à lui.
    vente_enregistree(session, [lot], vendeurs=[acheteur], acheteurs=[vendeur])
    bail.bailleur_id = vendeur.id
    _noter(session, bail, vendeur, "repris")
    assert _textes(historique_du_bailleur(bail.id, vendeur, session)) == ["Bail corrigé"]


# ── Ce qui s'efface ──────────────────────────────────────────────────────────


def test_au_bout_de_deux_ans_il_ne_reste_que_la_date_et_les_lots(session):
    lot, cs = lot_neuf(session, "12"), conseil(session)
    maintenant = horloge.maintenant()
    #  La purge est hebdomadaire : ce qu'elle laisse n'aura pas deux ans à son passage suivant.
    limite = maintenant - timedelta(days=CONSERVATION_VENTES_JOURS - CADENCE_PURGE_JOURS)
    vieille, recente, annulee = (
        vente_enregistree(session, [lot], vendeurs=[cs], sans_compte=[("Nouveau", "Zoé")], le=le)
        for le in (limite - JOUR, limite + JOUR, limite - JOUR)
    )
    annulee.annulee_le, annulee.annulee_par_id = limite, cs.id
    for vente in (vieille, recente, annulee):
        vente.enregistree_par_id = cs.id
        session.add(vente)
    session.commit()
    ids = [vieille.id, recente.id]

    assert purger(session, maintenant, maintenant.date())["ventes"] == 5
    session.commit()
    session.expire_all()
    restent = session.exec(select(Vente).order_by(Vente.id)).all()
    assert [(v.id, v.enregistree_par_id) for v in restent] == [(ids[0], None), (ids[1], cs.id)]
    assert restent[0].date_vente == (limite - JOUR).date()
    assert {p.vente_id for p in session.exec(select(VentePartie))} == {ids[1]}
    assert {v.vente_id for v in session.exec(select(VenteLot))} == set(ids)


def test_un_compte_supprime_ne_laisse_aucun_identifiant_dans_la_vente(session):
    lot, vendeur = lot_neuf(session, "12"), compte(session, nom="Ancien")
    vente = vente_enregistree(session, [lot], vendeurs=[vendeur])
    vente.enregistree_par_id = vendeur.id
    session.add(vente)
    session.commit()
    supprimer_compte(session, vendeur.id)
    session.commit()
    session.expire_all()
    (partie,) = session.exec(select(VentePartie)).all()
    assert (partie.compte_id, session.get(Vente, vente.id).enregistree_par_id) == (None, None)
    #  Personne à nommer : la ligne du fichier se juge encore, sans planter.
    ligne = _ligne(session, lot, "MARTIN Alix", horloge.maintenant() + JOUR)
    assert not lecteur_des_perimees(session)(ligne)
