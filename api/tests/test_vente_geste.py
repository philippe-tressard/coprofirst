"""Enregistrer une vente et l'annuler (#4129) : ce qui suit le lot, ce qui reste à la personne."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import SQLModel, select

from app.models.acces import Telecommande
from app.models.bailleur import GesteBail, LocationBail, RemiseObjet, StatutBail
from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.documents import Document
from app.models.roles import role_principal
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import Vente, VenteEffet, VentePartie
from app.routers.bailleur.historique import historique_du_bailleur
from app.schemas_ventes import VenteEnregistrement, VenteSaisie
from app.utils import horloge
from app.utils.suppression_compte import supprimer_compte
from app.utils.vente_avis import destinataires
from app.utils.vente_annulation import annuler, motif_de_refus
from app.utils.vente_geste import MOTIF_COMMANDE, enregistrer
from app.utils.vente_preparation import preparer
from app.utils.ventes import purger_ventes, rattacher_acheteurs
from tests.aides_base import compte
from tests.aides_location import (
    arrivant_saisi,
    conseil,
    lot_neuf,
    rattacher_au_lot,
    refus_leve,
    vigik_du_lot,
)

RESIDENT = StatutUtilisateur.copropriétaire_résident
BAILLEUR = StatutUtilisateur.copropriétaire_bailleur
LOCATAIRE = StatutUtilisateur.locataire


def _compte(session, nom, statut=RESIDENT, **champs):
    roles = {LOCATAIRE: "résident", BAILLEUR: "propriétaire"}.get(statut, "propriétaire,résident")
    roles = champs.pop("roles", roles)
    role = role_principal(roles.split(","), defaut="résident")
    return compte(session, nom=nom, statut=statut, roles_json=roles, role=role, **champs)


def _saisie(lots, vendeurs, acheteurs, **champs) -> dict:
    """`acheteurs` : des comptes, ou des couples (nom, prénom)."""
    return {
        "lot_ids": [lot.id for lot in lots],
        "date_vente": horloge.aujourd_hui(),
        "vendeur_ids": [v.id for v in vendeurs],
        "acheteurs": [
            {"nom": a[0], "prenom": a[1]} if isinstance(a, tuple) else {"compte_id": a.id}
            for a in acheteurs
        ],
        **champs,
    }


def _vendre(session, lots, vendeurs, acheteurs, *, acteur=None, **champs) -> Vente:
    """Le récapitulatif, puis l'enregistrement — comme l'écran."""
    saisie = _saisie(lots, vendeurs, acheteurs, **champs)
    plan = preparer(session, VenteSaisie(**saisie))
    vente, _ = enregistrer(
        session,
        VenteEnregistrement(**saisie, empreinte=plan.empreinte),
        acteur or conseil(session),
    )
    session.commit()
    session.expire_all()
    return vente


def _liens(session, lot) -> set[tuple]:
    return {
        (ul.user_id, ul.type_lien.value, ul.actif)
        for ul in session.exec(select(UserLot).where(UserLot.lot_id == lot.id))
    }


#: Ce qui garde la mémoire du geste : seul le reste doit revenir à l'identique.
_MEMOIRE = {"vente", "vente_lot", "vente_partie", "vente_effet", "geste_bail"}
#: L'heure et l'auteur du dernier geste sur un badge ; le motif d'une délégation, effacé.
_NE_REVIENT_PAS = {"modifie_le", "modifie_par_id", "motif"}


def _releve(session) -> dict:
    """Toute la base, hors ce qui garde la mémoire du geste."""
    session.expire_all()
    return {
        nom: sorted(
            str({k: v for k, v in ligne.items() if k not in _NE_REVIENT_PAS})
            for ligne in session.execute(table.select()).mappings()
        )
        for nom, table in SQLModel.metadata.tables.items()
        if nom not in _MEMOIRE
    }


# ── Ce qui suit le lot ───────────────────────────────────────────────────────


@pytest.mark.parametrize("numero", ["112", "212"], ids=["une place", "une cave"])
def test_vendre_un_lot_seul_ne_touche_ni_aux_autres_lots_ni_au_compte(session, numero):
    logement, vendu = lot_neuf(session, "12"), lot_neuf(session, numero)
    vendeur, voisin = _compte(session, "Ancien"), _compte(session, "Nouveau")
    for lot in (logement, vendu):
        rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    _vendre(session, [vendu], [vendeur], [voisin])
    assert _liens(session, logement) == {(vendeur.id, "propriétaire", True)}
    assert _liens(session, vendu) == {
        (vendeur.id, "propriétaire", False),
        (voisin.id, "propriétaire", True),
    }
    assert (vendeur.statut, vendeur.roles) == (RESIDENT, ["propriétaire", "résident"])


def test_le_bail_continue_avec_l_acheteur_sans_les_notes_du_vendeur(session):
    lot = lot_neuf(session, "12")
    vendeur, acheteur = _compte(session, "Ancien", BAILLEUR), _compte(session, "Nouveau", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.notes = "ce que le vendeur s'était noté"
    bail.bailleur_id = vendeur.id
    objet = RemiseObjet(bail_id=bail.id, type="cle", libelle="Clé", notes="double chez lui")
    session.add_all([bail, objet])
    session.commit()
    vente = _vendre(session, [lot], [vendeur], [acheteur])
    assert (bail.bailleur_id, bail.notes, objet.notes) == (acheteur.id, None, None)
    assert bail.locataire_nom == "Durand"
    #  Un seul instant : l'acheteur lit le geste de la vente, et rien de ce qui précède.
    gestes = [li.texte for li in historique_du_bailleur(bail.id, acheteur, session)]
    (trace,) = session.exec(select(GesteBail).where(GesteBail.geste == "vendu")).all()
    assert trace.le == vente.enregistree_le
    assert gestes == ["Lot vendu : le bail continue avec le nouveau copropriétaire"]


def test_acheteur_sans_compte_le_bail_attend_puis_revient_a_celui_que_le_conseil_a_designe(session):
    lot = lot_neuf(session, "12")
    vendeur = _compte(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.bailleur_id = vendeur.id
    session.add(bail)
    session.commit()
    acheteurs = [("Nouveau", "Zoé"), ("Martin", "Alix")]
    vente = _vendre(session, [lot], [vendeur], acheteurs, bailleur=1)
    assert bail.bailleur_id is None
    zoe = _compte(session, "Nouveau", BAILLEUR, prenom="Zoé")
    alix = _compte(session, "Martin", BAILLEUR, prenom="Alix")
    assert rattacher_acheteurs(session) == 2
    session.commit()
    assert bail.bailleur_id == alix.id
    #  Inscrits depuis, leurs liens s'annulent aussi.
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, conseil(session))
    session.commit()
    assert _liens(session, lot) == {(vendeur.id, "bailleur", True)}
    assert bail.bailleur_id == vendeur.id
    assert zoe.actif


def test_un_coproprietaire_reste_garde_son_bail_et_sa_part(session):
    lot = lot_neuf(session, "12")
    reste, part, acheteur = (
        _compte(session, nom, BAILLEUR) for nom in ("Ancien", "Martin", "Nouveau")
    )
    for u in (reste, part):
        rattacher_au_lot(session, u, lot, TypeLien.bailleur)
    bail = session.get(LocationBail, arrivant_saisi(session, reste, lot).id)
    bail.bailleur_id = reste.id
    session.add(bail)
    session.commit()
    _vendre(session, [lot], [part], [acheteur])
    assert bail.bailleur_id == reste.id
    assert (reste.id, "bailleur", True) in _liens(session, lot)
    assert (part.id, "bailleur", False) in _liens(session, lot)


# ── Les badges ───────────────────────────────────────────────────────────────


def test_le_badge_reste_au_lot_et_se_reprend_au_vendeur_celui_d_ailleurs_se_demande(session):
    vendu, garde = lot_neuf(session, "112"), lot_neuf(session, "12")
    vendeur, acheteur = _compte(session, "Ancien"), _compte(session, "Nouveau")
    for lot in (vendu, garde):
        rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    du_lot = vigik_du_lot(session, vendu, "V-1", user_id=vendeur.id)
    du_reste = vigik_du_lot(session, garde, "V-2", user_id=vendeur.id)
    sans_lot = Telecommande(code="T-1", user_id=vendeur.id)
    session.add(sans_lot)
    session.commit()
    saisie = _saisie([vendu], [vendeur], [acheteur])
    plan = preparer(session, VenteSaisie(**saisie))
    assert [(cle, o.id) for cle, o, _ in plan.sans_reponse] == [("telecommande", sans_lot.id)]
    refus = refus_leve(
        lambda: enregistrer(
            session, VenteEnregistrement(**saisie, empreinte=plan.empreinte), conseil(session)
        )
    )
    assert refus[0] == 422
    reponse = [{"type_acces": "telecommande", "objet_id": sans_lot.id, "rendu": True}]
    _vendre(session, [vendu], [vendeur], [acheteur], badges=reponse)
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
    vendeur = _compte(session, "Ancien", roles="conseil_syndical,propriétaire,résident")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    proche = _compte(session, "Second")
    aide = Delegation(mandant_id=vendeur.id, aidant_id=proche.id, statut=StatutDelegation.active)
    session.add(aide)
    session.commit()
    choix = [{"compte_id": vendeur.id, "devenir": devenir}]
    _vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")], devenirs=choix)
    assert (aide.statut == StatutDelegation.active) is (devenir == "garde")
    assert (vendeur.statut, sorted(vendeur.roles)) == (statut, roles)


def test_le_vendeur_qui_reste_locataire_garde_le_lot_et_ses_badges(session):
    lot = lot_neuf(session, "12")
    vendeur, acheteur = _compte(session, "Ancien"), _compte(session, "Nouveau", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    badge = vigik_du_lot(session, lot, "V-1", user_id=vendeur.id)
    choix = [{"compte_id": vendeur.id, "devenir": "locataire"}]
    #  Prévenu une fois, et comme vendeur : il est aussi le locataire du lot.
    plan = preparer(session, VenteSaisie(**_saisie([lot], [vendeur], [acheteur], devenirs=choix)))
    _vendre(session, [lot], [vendeur], [acheteur], devenirs=choix)
    assert _liens(session, lot) == {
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
    vendeur, locataire = _compte(session, "Ancien", BAILLEUR), _compte(session, "Durand", LOCATAIRE)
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
    plan = preparer(session, VenteSaisie(**_saisie([lot], [vendeur], [locataire])))
    assert any("terminez d'abord son bail" in b for b in plan.blocages)
    bail.statut = StatutBail.termine
    session.add(bail)
    session.commit()
    _vendre(session, [lot], [vendeur], [locataire])
    assert locataire.statut == RESIDENT
    assert (locataire.id, "propriétaire", True) in _liens(session, lot)
    assert bail.bailleur_id == vendeur.id  # un bail terminé reste à qui l'avait signé


# ── Ce qui empêche ───────────────────────────────────────────────────────────


def test_ce_qui_empeche_la_vente_se_lit_avant(session):
    lot = lot_neuf(session, "12")
    vendeur, co = _compte(session, "Ancien"), _compte(session, "Martin")
    rattacher_au_lot(session, vendeur, lot, TypeLien.propriétaire)
    session.add(Document(titre="Acte", perimetre="lot", lot_id=lot.id, fichier_nom="a.pdf"))
    session.commit()
    demain = horloge.aujourd_hui() + timedelta(days=1)
    blocages = " ".join(
        preparer(session, VenteSaisie(**_saisie([lot], [], [vendeur], date_vente=demain))).blocages
        + preparer(session, VenteSaisie(**_saisie([lot], [vendeur], [vendeur]))).blocages
    )
    for morceau in ("le jour de la signature", "Cochez qui vend", "« Acte »", "vendre et acheter"):
        assert morceau in blocages
    code, _ = refus_leve(
        lambda: preparer(session, VenteSaisie(**_saisie([lot], [co], [("Nouveau", "Zoé")])))
    )
    assert code == 422


def test_un_lot_change_depuis_le_recapitulatif_refuse_l_enregistrement(session):
    lot = lot_neuf(session, "12")
    vendeur = _compte(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    saisie = _saisie([lot], [vendeur], [("Nouveau", "Zoé")])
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


# ── Annuler ──────────────────────────────────────────────────────────────────


@pytest.fixture()
def tout(session):
    """Un vendeur dont le dernier lot porte tout ce qu'une vente change."""
    lot = lot_neuf(session, "12")
    #  Des rôles réglés à la main : l'annulation rend ceux-là, pas ceux de son profil.
    vendeur = _compte(session, "Ancien", BAILLEUR, roles="propriétaire,résident")
    acheteur = _compte(session, "Nouveau", LOCATAIRE)
    agence, proche = _compte(session, "Martin", BAILLEUR), _compte(session, "Second")
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    rattacher_au_lot(session, agence, lot, TypeLien.mandataire)
    servi = arrivant_saisi(session, vendeur, lot)
    bail = session.get(LocationBail, servi.id)
    bail.bailleur_id, bail.notes = vendeur.id, "à lui"
    objet = RemiseObjet(bail_id=bail.id, type="cle", libelle="Clé", notes="à lui aussi")
    mandat = Mandat(
        bailleur_id=vendeur.id,
        mandataire_id=agence.id,
        lot_id=lot.id,
        date_debut=horloge.aujourd_hui() - timedelta(days=30),
        date_fin=horloge.aujourd_hui() + timedelta(days=300),
    )
    delegation = Delegation(
        mandant_id=vendeur.id, aidant_id=proche.id, statut=StatutDelegation.active
    )
    commande = CommandeAcces(user_id=vendeur.id, lot_id=lot.id, type="vigik")
    session.add_all([bail, objet, mandat, delegation, commande])
    session.commit()
    badge = vigik_du_lot(session, lot, "V-1", user_id=vendeur.id)
    return {
        "lot": lot,
        "vendeur": vendeur,
        "acheteur": acheteur,
        "bail": bail,
        "objet": objet,
        "mandat": mandat,
        "delegation": delegation,
        "commande": commande,
        "badge": badge,
    }


def test_annuler_rend_la_base_a_l_identique(session, tout):
    acteur = conseil(session)
    avant = _releve(session)
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]], acteur=acteur)
    assert tout["commande"].motif_refus == MOTIF_COMMANDE
    assert tout["delegation"].statut == StatutDelegation.revoquee
    assert not tout["mandat"].actif
    #  Chaque nature d'effet est éprouvée : une nature neuve doit entrer dans ce test.
    from app.models.ventes import NatureEffet

    natures = set(session.exec(select(VenteEffet.nature)).all())
    assert natures == {n.value for n in NatureEffet}
    annuler(session, vente, acteur)
    session.commit()
    assert _releve(session) == avant
    assert session.exec(select(VenteEffet)).all() == []
    assert refus_leve(lambda: annuler(session, vente, acteur))[0] == 409


def test_annuler_efface_le_nom_d_un_acheteur_sans_compte(session, tout):
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [("Nouveau", "Zoé")])
    annuler(session, vente, conseil(session))
    session.commit()
    parties = session.exec(select(VentePartie).where(VentePartie.vente_id == vente.id)).all()
    assert {(p.nom, p.prenom) for p in parties} == {(None, None)}
    assert _compte(session, "Nouveau", BAILLEUR, prenom="Zoé") and rattacher_acheteurs(session) == 0


def _termine(session, t):
    t["bail"].statut = StatutBail.termine
    return t["bail"]


def _corrige(session, t):
    from app.models.bailleur import NatureGeste
    from app.utils.historique_bail import tracer

    tracer(session, t["bail"], NatureGeste.corrige, t["acheteur"].id)


def _remet(session, t):
    t["badge"].user_id = t["acheteur"].id
    return t["badge"]


def _perd(session, t):
    from app.utils.acces_gestes import noter_modifie

    noter_modifie(t["badge"], t["acheteur"])
    return t["badge"]


def _supprime_badge(session, t):
    session.delete(t["badge"])


def _accepte(session, t):
    t["commande"].statut = StatutCommande.acceptee
    return t["commande"]


def _change_profil(session, t):
    t["vendeur"].statut = RESIDENT
    return t["vendeur"]


def _revend(session, t):
    _vendre(session, [t["lot"]], [t["acheteur"]], [("Mercier", "Lou")])


@pytest.mark.parametrize(
    ("depuis", "dit"),
    [
        (_termine, "bail"),
        (_corrige, "bail"),
        (_remet, "badge"),
        (_perd, "badge"),
        (_supprime_badge, "supprimé"),
        (_accepte, "demande de badge"),
        (_change_profil, "profil"),
        (_revend, "revendu"),
    ],
)
def test_un_geste_fait_depuis_la_vente_empeche_de_l_annuler(session, tout, depuis, dit):
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    assert motif_de_refus(session, vente) is None
    change = depuis(session, tout)
    if change is not None:
        session.add(change)
    session.commit()
    session.expire_all()
    assert dit in motif_de_refus(session, vente)


@pytest.mark.parametrize("qui", ["vendeur", "acheteur"])
def test_un_vendeur_ou_un_acheteur_peut_supprimer_son_compte(session, tout, qui):
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    compte_id = tout[qui].id
    supprimer_compte(session, compte_id)
    session.commit()
    session.expire_all()
    assert session.get(Utilisateur, compte_id) is None
    assert motif_de_refus(session, vente) is not None


def test_la_purge_efface_les_notes_du_vendeur_et_ferme_l_annulation(session, tout):
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    assert "à lui" in set(session.exec(select(VenteEffet.note)).all())
    vente.enregistree_le -= timedelta(days=3 * 365)
    vente.date_vente -= timedelta(days=3 * 365)
    session.add(vente)
    session.commit()
    purger_ventes(session, horloge.maintenant())
    session.commit()
    assert session.exec(select(VenteEffet)).all() == []
    assert session.exec(select(VentePartie)).all() == []
    assert "trop ancienne" in motif_de_refus(session, vente)


def test_la_vente_se_lit_dans_l_historique_du_bail_et_son_annulation_aussi(session, tout):
    vente = _vendre(session, [tout["lot"]], [tout["vendeur"]], [tout["acheteur"]])
    annuler(session, vente, conseil(session))
    session.commit()
    gestes = session.exec(select(GesteBail.geste).order_by(GesteBail.id)).all()
    assert gestes[-2:] == ["vendu", "vente_annulee"]
