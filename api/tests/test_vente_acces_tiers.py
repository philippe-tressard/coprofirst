"""Ce que la vente retire à ceux qui avaient le lot POUR le vendeur, et ce que l'acheteur ne lit
pas (#4129).

Chaque cas vient de la relecture de la politique acceptée : la phrase était vraie dans le cas
simple, fausse dans celui-ci.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.acces import PersonneExterieure, VigikImport
from app.models.bailleur import GesteBail, LocationBail, NatureGeste
from app.models.core import Mandat, StatutUtilisateur, TypeLien, UserLot
from app.models.delegations import Delegation, StatutDelegation
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import VentePartie
from app.routers.bailleur.historique import historique_du_bailleur
from app.schemas_ventes import VenteSaisie
from app.utils import horloge, taches
from app.utils.acces_personne_exterieure import PersonneExterieureBody, remettre
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.historique_bail import tracer
from app.utils.purge_ventes import ID_TACHE, effacer_les_ventes_echues
from app.utils.resolution_acces import detenteur_actuel
from app.utils.retour_lot import gestes_sans_bail
from app.utils.vente_acheteurs import acheteurs_sans_compte, confirmer_l_acheteur
from app.utils.vente_annulation import annuler, motif_de_refus
from app.utils.vente_apercu import dire
from app.utils.vente_fiche import lots_a_vendre
from app.utils.vente_preparation import preparer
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


def _recit(session, lots, vendeurs, acheteurs, **champs):
    saisie = VenteSaisie(**saisie_de(lots, vendeurs, acheteurs, **champs))
    return dire(session, preparer(session, saisie))


def _lien(session, compte, lot):
    lien = select(UserLot).where(UserLot.user_id == compte.id, UserLot.lot_id == lot.id)
    return session.exec(lien).one()


def _proposes(session, lot) -> list[tuple[int, bool]]:
    return [(c.compte_id, c.pour_autrui) for c in lots_a_vendre(session, lot)[0].coproprietaires]


# ── Qui gérait ou aidait pour le vendeur ─────────────────────────────────────


def test_sans_autre_coproprietaire_l_acces_du_gestionnaire_finit_sans_mandat_ni_question(
    session, lot, vendeur
):
    tiers = _tiers(session, lot, GESTIONNAIRE, TypeLien.mandataire)
    badge = vigik_du_lot(session, lot, "V-3", user_id=tiers.id)
    acheteur, acteur = compte_de(session, "Nouveau"), conseil(session)
    assert session.exec(select(Mandat)).all() == []
    avant = releve_de_la_base(session)
    recit = _recit(session, [lot], [vendeur], [acheteur])
    assert recit.pret and recit.acces_a_dire == []
    assert any("gérait ou aidait pour le vendeur" in p for p in recit.changements)
    assert [p.split(",")[0] for p in recit.a_reprendre] == ["Vigik V-3"], "le sien aussi"
    vente = vendre(session, [lot], [vendeur], [acheteur], acteur=acteur)
    assert (tiers.id, "mandataire", False) in liens_du_lot(session, lot)
    assert badge.user_id is None
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


@pytest.mark.parametrize("statut", [GESTIONNAIRE, AIDANT])
@pytest.mark.parametrize("fin", [True, False])
def test_un_lien_recopie_ne_vend_pas_d_office_et_se_demande(session, lot, vendeur, statut, fin):
    """Il peut aussi posséder une part : seul le conseil le sait."""
    tiers = _tiers(session, lot, statut, TypeLien.bailleur)
    acheteur, acteur = compte_de(session, "Nouveau"), conseil(session)
    assert _proposes(session, lot) == [(vendeur.id, False), (tiers.id, True)]
    recit = _recit(session, [lot], [vendeur], [acheteur])
    (demande,) = recit.acces_a_dire
    assert not recit.pret and demande.fin is None
    refus = refus_leve(lambda: vendre(session, [lot], [vendeur], [acheteur], acteur=acteur))
    assert refus[0] == 422
    session.rollback()
    avant = releve_de_la_base(session)
    reponse = {"acces": [{"lien_id": demande.lien_id, "fin": fin}]}
    if not fin:
        inchange = _recit(session, [lot], [vendeur], [acheteur], **reponse).inchange
        assert any("garde son accès à" in p for p in inchange)
    vente = vendre(session, [lot], [vendeur], [acheteur], acteur=acteur, **reponse)
    assert (tiers.id, "bailleur", not fin) in liens_du_lot(session, lot)
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


def test_l_aidant_qui_possede_une_part_peut_la_vendre_et_seul_sur_le_lot_il_vend_d_office(
    session, lot, vendeur
):
    fils = _tiers(session, lot, AIDANT, TypeLien.propriétaire)
    vendre(session, [lot], [vendeur, fils], [compte_de(session, "Nouveau")])
    assert (fils.id, "propriétaire", False) in liens_du_lot(session, lot)
    sien = lot_neuf(session, "13")
    rattacher_au_lot(session, fils, sien, TypeLien.propriétaire)
    assert _proposes(session, sien) == [(fils.id, False)]


def test_l_aidant_d_une_personne_sans_compte_ne_vend_pas_a_sa_place(session, lot):
    """Son compte supprimé, il est seul sur le lot. Le conseil le décoche, et dit pour qui."""
    aidant, acheteur = (
        _tiers(session, lot, AIDANT, TypeLien.propriétaire),
        compte_de(session, "Nouveau"),
    )
    (demande,) = _recit(session, [lot], [], [acheteur]).acces_a_dire
    vendre(session, [lot], [], [acheteur], acces=[{"lien_id": demande.lien_id, "fin": True}])
    assert (aidant.id, "propriétaire", False) in liens_du_lot(session, lot)
    assert [p.role for p in session.exec(select(VentePartie)).all()] == ["acheteur"]


def test_sans_vendeur_inscrit_la_vente_d_une_part_s_enregistre_et_le_dit(session, lot, vendeur):
    recit = _recit(session, [lot], [], [compte_de(session, "Nouveau")])
    assert recit.pret
    (dit,) = recit.avertissements
    assert "Aucun vendeur coché" in dit and "en garde une part" in dit


def test_le_vendeur_qui_gere_un_autre_lot_de_la_vente_en_perd_aussi_l_acces(session, lot, vendeur):
    autre, proprietaire = lot_neuf(session, "112"), compte_de(session, "Martin", BAILLEUR)
    rattacher_au_lot(session, proprietaire, autre, TypeLien.bailleur)
    rattacher_au_lot(session, vendeur, autre, TypeLien.mandataire)
    badge, acteur = vigik_du_lot(session, autre, "V-2", user_id=vendeur.id), conseil(session)
    avant = releve_de_la_base(session)
    vente = vendre(
        session, [lot, autre], [vendeur, proprietaire], [("Nouveau", "Zoé")], acteur=acteur
    )
    assert (vendeur.id, "mandataire", False) in liens_du_lot(session, autre)
    assert badge.user_id is None
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


@pytest.mark.parametrize("relie", [True, False])
def test_l_aidant_d_un_vendeur_reste_locataire_garde_l_acces_comme_locataire(
    session, lot, vendeur, relie
):
    aidant, acheteur = (
        _tiers(session, lot, AIDANT, TypeLien.bailleur),
        compte_de(session, "Nouveau", BAILLEUR),
    )
    badge, acteur = vigik_du_lot(session, lot, "V-4", user_id=aidant.id), conseil(session)
    if relie:
        active = StatutDelegation.active
        session.add(Delegation(mandant_id=vendeur.id, aidant_id=aidant.id, statut=active))
        session.commit()
    avant = releve_de_la_base(session)
    reponses = {
        "devenirs": [{"compte_id": vendeur.id, "devenir": "locataire"}],
        "acces": [{"lien_id": _lien(session, aidant, lot).id, "fin": True}],
    }
    inchange = _recit(session, [lot], [vendeur], [acheteur], **reponses).inchange
    assert any("aide un vendeur resté locataire" in p for p in inchange)
    vente = vendre(session, [lot], [vendeur], [acheteur], acteur=acteur, **reponses)
    assert (aidant.id, "locataire", True) in liens_du_lot(session, lot)
    assert badge.user_id == aidant.id
    assert coproprietaires_des_lots(session, [lot.id]) == {lot.id: {acheteur.id}}
    annuler(session, vente, acteur)
    session.commit()
    assert releve_de_la_base(session) == avant


def test_ni_une_ligne_importee_ni_une_demande_ne_rend_un_badge_au_gestionnaire(
    session, lot, vendeur
):
    agence, acteur = _tiers(session, lot, GESTIONNAIRE, TypeLien.mandataire), conseil(session)
    ligne = VigikImport(user_proprietaire_id=agence.id, lot_id=lot.id)
    demande = CommandeAcces(user_id=agence.id, lot_id=lot.id, type="vigik")
    session.add(demande)
    session.commit()
    assert detenteur_actuel(session, ligne) == agence.id
    vente = vendre(session, [lot], [vendeur], [compte_de(session, "Nouveau")], acteur=acteur)
    assert detenteur_actuel(session, ligne) is None
    assert demande.statut == StatutCommande.refusee
    annuler(session, vente, acteur)
    session.commit()
    assert detenteur_actuel(session, ligne) == agence.id
    assert demande.statut == StatutCommande.en_attente


def test_le_lien_du_vendeur_aidant_de_profil_reste_apres_deux_ans(session, lot, vendeur):
    fils = _tiers(session, lot, AIDANT, TypeLien.propriétaire)
    rattacher_au_lot(session, fils, lot_neuf(session, "13"), TypeLien.propriétaire)
    vendre(session, [lot], [vendeur, fils], [("Nouveau", "Zoé")])
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert (fils.id, "propriétaire", False) in liens_du_lot(session, lot)


@pytest.mark.parametrize(
    ("relie_a", "attendu"),
    [
        ((), "question"),
        (("vendeur",), "fin"),
        (("reste",), "garde"),
        (("vendeur", "reste"), "question"),
    ],
)
@pytest.mark.parametrize("par", ["mandat", "delegation", "inscription"])
def test_a_la_vente_d_une_part_le_gestionnaire_suit_celui_pour_qui_il_gere(
    session, lot, vendeur, relie_a, attendu, par
):
    reste = compte_de(session, "Martin", BAILLEUR)
    rattacher_au_lot(session, reste, lot, TypeLien.bailleur)
    tiers = _tiers(session, lot, GESTIONNAIRE, TypeLien.mandataire)
    for qui in relie_a:
        pour = {"vendeur": vendeur, "reste": reste}[qui]
        if par == "mandat" or (par == "inscription" and tiers.nom_aide):
            jour = horloge.aujourd_hui()
            session.add(
                Mandat(bailleur_id=pour.id, mandataire_id=tiers.id, lot_id=lot.id, date_debut=jour)
            )
        elif par == "delegation":
            active = StatutDelegation.active
            session.add(Delegation(mandant_id=pour.id, aidant_id=tiers.id, statut=active))
        else:
            tiers.nom_aide, tiers.prenom_aide = pour.nom.upper(), pour.prenom
            session.add(tiers)
    #  Une délégation terminée ne dit plus rien.
    revoquee = StatutDelegation.revoquee
    session.add(Delegation(mandant_id=vendeur.id, aidant_id=tiers.id, statut=revoquee))
    session.commit()
    acheteur = compte_de(session, "Nouveau")
    demandes = _recit(session, [lot], [vendeur], [acheteur]).acces_a_dire
    assert [d.lien_id for d in demandes] == (
        [_lien(session, tiers, lot).id] if attendu == "question" else []
    )
    if attendu != "question":
        vendre(session, [lot], [vendeur], [acheteur])
        assert (tiers.id, "mandataire", attendu == "garde") in liens_du_lot(session, lot)


def test_le_bail_enregistre_par_le_gestionnaire_passe_aussi_a_l_acheteur(session, lot, vendeur):
    tiers, acheteur = (
        _tiers(session, lot, GESTIONNAIRE, TypeLien.mandataire),
        compte_de(session, "Nouveau", BAILLEUR),
    )
    bail = session.get(LocationBail, arrivant_saisi(session, vendeur, lot).id)
    bail.bailleur_id = tiers.id
    session.add(bail)
    session.commit()
    vendre(session, [lot], [vendeur], [acheteur])
    assert bail.bailleur_id == acheteur.id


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


def test_le_gestionnaire_confirme_acheteur_d_une_societe_n_empeche_pas_d_annuler(session, lot):
    vendeur = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, vendeur, lot, TypeLien.bailleur)
    gerant, acteur = _tiers(session, lot, BAILLEUR, TypeLien.mandataire), conseil(session)
    avant = liens_du_lot(session, lot)
    vente = vendre(session, [lot], [vendeur], [("SCI Les Tilleuls", None)])
    (partie,) = acheteurs_sans_compte(session, vente.id)
    confirmer_l_acheteur(session, vente, partie.id, gerant, acteur)
    session.commit()
    assert motif_de_refus(session, vente) is None
    annuler(session, vente, acteur)
    session.commit()
    assert liens_du_lot(session, lot) == avant


def test_au_bout_de_deux_ans_le_lien_eteint_de_l_aidant_s_efface_celui_du_vendeur_reste(
    session, lot, vendeur
):
    aidant = _tiers(session, lot, AIDANT, TypeLien.bailleur)
    acheteur = compte_de(session, "Nouveau")
    fin = {"acces": [{"lien_id": _lien(session, aidant, lot).id, "fin": True}]}
    vendre(session, [lot], [vendeur], [acheteur], **fin)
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
    recit = _recit(session, [lot], [vendeur], [acheteur])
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


def test_sans_bail_seul_celui_qui_entre_par_la_vente_ne_lit_rien_d_avant(session, lot, vendeur):
    reste, tiers, acheteur = (
        compte_de(session, nom, BAILLEUR) for nom in ("Martin", "Durand", "Nouveau")
    )
    for compte in (reste, tiers):
        rattacher_au_lot(session, compte, lot, TypeLien.bailleur)
    locataire = compte_de(session, "Locataire", StatutUtilisateur.locataire)

    def noter(par, commentaire):
        session.add(
            GesteBail(
                lot_id=lot.id,
                bailleur_id=par.id,
                acteur_id=par.id,
                locataire_id=locataire.id,
                geste=NatureGeste.retire.value,
                commentaire=commentaire,
                le=horloge.maintenant(),
            )
        )
        session.commit()

    def lus(lecteur):
        faits = gestes_sans_bail(session, lot_ids=[lot.id], lecteur_id=lecteur.id)
        return {g.commentaire for g in faits}

    noter(reste, "a")
    noter(tiers, "b")
    vendre(session, [lot], [vendeur], [acheteur])
    assert [lus(c) for c in (reste, tiers, acheteur)] == [{"a", "b"}, {"a", "b"}, set()]
    #  Ni l'administration, ni un fichier, ni l'agence de l'acheteur n'ouvrent ce qui précède.
    relie_apres = compte_de(session, "Relié", BAILLEUR)
    rattacher_au_lot(session, relie_apres, lot, TypeLien.bailleur)
    assert lus(relie_apres) == set()
    noter(reste, "c")
    assert lus(acheteur) == lus(relie_apres) == {"c"}
    #  Celui qui rachète la part de l'autre n'entre pas : il lisait déjà tout.
    vendre(session, [lot], [tiers], [reste])
    assert (lus(reste), lus(acheteur)) == ({"a", "c"}, {"c"})
    #  Deux ans après, la vente ne dit plus qui est entré : chacun garde ses propres gestes.
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert (lus(reste), lus(acheteur)) == ({"a", "c"}, set())
    #  Le conseil et le locataire concerné lisent tout, à tout moment.
    assert {g.commentaire for g in gestes_sans_bail(session)} == {"a", "b", "c"}
    siens = gestes_sans_bail(session, locataire_id=locataire.id)
    assert {g.commentaire for g in siens} == {"a", "b", "c"}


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


def test_l_echec_sur_les_notes_n_empeche_pas_d_effacer_les_noms(session, lot, vendeur, monkeypatch):
    from app.utils import purge_ventes

    def echouer(_session):
        raise RuntimeError("notes")

    monkeypatch.setattr(purge_ventes, "oublier_les_notes", echouer)
    vendre(session, [lot], [vendeur], [("Nouveau", "Zoé")])
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    assert session.exec(select(VentePartie)).all() == []
