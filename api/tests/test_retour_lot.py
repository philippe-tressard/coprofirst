"""Un locataire rend un lot, le bailleur le donne ou le retire (#4055).

Ce que le test tient :

- le lot rendu, avec ou sans bail, quitte le locataire tout de suite, ses badges reviennent,
  et le motif, le commentaire, l'auteur et la date se lisent des deux côtés ;
- le seul logement, le dernier lot, celui d'un autre et celui qu'on a réattribué ne se rendent pas ;
- un lot rendu ou retiré ne revient pas d'office ;
- chaque copropriétaire inscrit est averti, sinon le gestionnaire du site ;
- le commentaire se lit des parties, d'elles seules, et s'efface trois ans après.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from pydantic import ValidationError
from sqlmodel import select

from app.models.bailleur import GesteBail, LocationBail, StatutBail
from app.models.copropriete import TypeLot
from app.models.core import Notification, StatutUtilisateur, TypeLien, UserLot
from app.routers.bailleur import retour
from app.routers.bailleur.baux import creer_bail_multi, terminer_bail
from app.routers.bailleur.commun import BailCreateMulti, BailTerminer
from app.routers.bailleur.historique import historique_du_bailleur, historique_du_locataire
from app.utils.purge_historique_bail import purger_historique_bail
from app.utils.rattachement_locataire import lier_locataire
from app.utils.retour_lot import lots_ecartes, lots_loues, refus_de_rendre
from tests.aides_base import compte
from tests.aides_location import (
    conseil,
    en_main,
    lot_neuf,
    rattacher_au_lot,
    refus_leve,
    vigik_du_lot,
)
from tests.conftest import requete_de_test

REQ = requete_de_test("/bailleur/mes-lots-loues")


def _situation(session, *, bail_parking: bool, proprietaires: int = 1):
    """Un locataire, son logement sous bail, et un parking sous bail ou par le seul lien."""
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)
    proprios = [compte(session, prefixe=f"bailleur{i}") for i in range(proprietaires)]
    logement, parking = lot_neuf(session, "12"), lot_neuf(session, "490")
    logement.type, parking.type = TypeLot.appartement, TypeLot.parking
    for p in proprios:
        for lot in (logement, parking):
            rattacher_au_lot(session, p, lot, TypeLien.propriétaire)
    for lot in (logement, parking) if bail_parking else (logement,):
        session.add(LocationBail(lot_id=lot.id, bailleur_id=proprios[0].id, locataire_id=loc.id))
    if not bail_parking:
        lier_locataire(session, loc.id, [parking])
    session.commit()
    return loc, proprios, logement, parking


def _rendre(session, loc, lot, motif="jamais_remis", commentaire=None):
    data = retour.RetourLot(motif=motif, commentaire=commentaire)
    retour.rendre_un_lot(REQ, lot.id, data, loc, session)


def _cloches(session, compte_) -> list[tuple[str, str]]:
    return session.exec(
        select(Notification.titre, Notification.lien).where(
            Notification.destinataire_id == compte_.id
        )
    ).all()


# ── Rendre ───────────────────────────────────────────────────────────────────


def test_un_lot_sous_bail_se_rend_avec_ses_badges_et_se_lit_des_deux_cotes(session):
    loc, (proprio,), logement, parking = _situation(session, bail_parking=True)
    lier_locataire(session, loc.id, [parking])
    badge = vigik_du_lot(session, parking, "V-1", chez_locataire=True, user_id=loc.id)
    _rendre(session, loc, parking, commentaire="  Aucune télécommande reçue  ")

    assert set(lots_loues(session, loc.id)) == {logement.id}, "le bail ET le lien s'éteignent"
    bail = session.exec(select(LocationBail).where(LocationBail.lot_id == parking.id)).one()
    assert bail.statut == StatutBail.termine and bail.date_sortie_reelle
    assert en_main(session, badge) == (False, None, proprio.id)
    for lignes in (
        historique_du_bailleur(bail.id, proprio, session),
        historique_du_locataire(bail.id, loc, session),
    ):
        (ligne,) = [x for x in lignes if x.texte == "Lot rendu par le locataire"]
        assert ligne.commentaire == "Aucune télécommande reçue"
        assert ligne.precisions[0] == "Motif : lot jamais remis au locataire"
        assert ligne.auteur and ligne.le
    assert _cloches(session, proprio) == [
        ("Un locataire a rendu un lot", "/mon-lot/location/archives")
    ]


def test_un_lot_sans_bail_se_rend_aussi(session):
    loc, (proprio,), logement, parking = _situation(session, bail_parking=False)
    badge = vigik_du_lot(session, parking, "V-2", chez_locataire=True, user_id=loc.id)
    _rendre(session, loc, parking, motif="rendu", commentaire="Clé rendue le 3")
    assert set(lots_loues(session, loc.id)) == {logement.id}
    assert en_main(session, badge)[0] is False
    (du_bailleur,) = retour.lots_rendus_au_bailleur(proprio, session)
    (du_locataire,) = retour.mes_lots_rendus(loc, session)
    (du_conseil,) = retour.lots_rendus_du_conseil(conseil(session), session)
    assert du_bailleur.locataire and du_locataire.locataire is None
    for servi in (du_bailleur, du_locataire, du_conseil):
        assert servi.lot_id == parking.id
        (ligne,) = servi.historique
        assert ligne.commentaire == "Clé rendue le 3"
        assert ligne.precisions == ["Motif : lot rendu au bailleur"]
    assert len(_cloches(session, proprio)) == 1


def test_le_badge_du_lot_remis_par_le_bail_du_logement_revient(session):
    """La télécommande du parking, remise avec le logement, suit le parking (#3968)."""
    loc, (proprio,), logement, parking = _situation(session, bail_parking=False)
    bail = session.exec(select(LocationBail).where(LocationBail.lot_id == logement.id)).one()
    commun = {"chez_locataire": True, "user_id": loc.id, "bail_id": bail.id}
    du_parking = vigik_du_lot(session, parking, "V-3", **commun)
    du_logement = vigik_du_lot(session, logement, "V-4", **commun)
    _rendre(session, loc, parking)
    assert en_main(session, du_parking)[:2] == (False, None)
    assert en_main(session, du_logement) == (True, bail.id, loc.id)


def test_deux_coproprietaires_sont_avertis_et_lisent(session):
    loc, proprios, _logement, parking = _situation(session, bail_parking=False, proprietaires=2)
    _rendre(session, loc, parking)
    for p in proprios:
        assert len(_cloches(session, p)) == 1
        assert len(retour.lots_rendus_au_bailleur(p, session)) == 1


def test_sans_proprietaire_inscrit_le_gestionnaire_est_averti(session, monkeypatch):
    gestionnaire = compte(session, prefixe="gest")
    monkeypatch.setattr(
        "app.utils.rattachement_bailleur.site_manager_user_id", lambda _s: gestionnaire.id
    )
    loc, _aucun, _logement, parking = _situation_sans_proprietaire(session)
    _rendre(session, loc, parking)
    assert _cloches(session, gestionnaire) == [
        ("Un locataire a rendu un lot", "/espace-cs/baux/archives")
    ]


def _situation_sans_proprietaire(session):
    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)
    lots = [lot_neuf(session, n) for n in ("12", "490")]
    lier_locataire(session, loc.id, lots)
    session.commit()
    return loc, None, *lots


# ── Ne pas rendre ────────────────────────────────────────────────────────────


def test_le_dernier_lot_et_celui_d_un_autre_ne_se_rendent_pas(session):
    loc, (proprio,), logement, parking = _situation(session, bail_parking=True)
    voisin = compte(session, prefixe="voisin")
    offerts = {o.lot_id: o.peut_rendre for o in retour.mes_lots_a_rendre(loc, session)}
    assert offerts == {logement.id: False, parking.id: True}
    assert refus_leve(lambda: _rendre(session, loc, logement))[0] == 409, "seul logement"
    for etranger in (voisin, proprio, conseil(session)):
        assert refus_leve(lambda e=etranger: _rendre(session, e, parking))[0] == 403
    _rendre(session, loc, parking)
    statut, motif = refus_leve(lambda: _rendre(session, loc, logement))
    assert statut == 409 and "seul logement" in motif
    assert refus_leve(lambda: _rendre(session, loc, parking))[0] == 403, "déjà rendu"
    (reste,) = retour.mes_lots_a_rendre(loc, session)
    assert (reste.lot_id, reste.peut_rendre) == (logement.id, False) and reste.refus == motif


def test_le_bailleur_est_prioritaire_un_lot_reattribue_ne_se_rend_plus(session):
    loc, (proprio,), _logement, parking = _situation(session, bail_parking=True)
    _rendre(session, loc, parking)
    (neuf,) = creer_bail_multi(
        requete_de_test("/bailleur/baux"),
        BailCreateMulti(lot_ids=[parking.id], locataire_id=loc.id),
        proprio,
        session,
    )
    statut, motif = refus_leve(lambda: _rendre(session, loc, parking))
    assert statut == 409 and "réattribué" in motif
    #  Il peut encore le dire, et le bailleur le lit.
    dire = retour.CommentaireBail(commentaire="Je n'ai toujours pas la clé")
    retour.commenter_en_locataire(REQ, neuf.id, dire, loc, session)
    derniere = historique_du_bailleur(neuf.id, proprio, session)[0]
    assert (derniere.texte, derniere.commentaire) == ("Commentaire", dire.commentaire)


def test_la_regle_pure():
    assert refus_de_rendre(2, {1, 2}, set(), {1}) is None
    assert "seul lot" in refus_de_rendre(2, {2}, set(), set())
    assert "réattribué" in refus_de_rendre(2, {1, 2}, {2}, {1})
    #  Rendre son seul logement mettrait fin au bail d'habitation d'un clic, parking gardé.
    assert "seul logement" in refus_de_rendre(1, {1, 2}, set(), {1})
    assert refus_de_rendre(1, {1, 2}, set(), {1, 2}) is None, "de deux logements, un se rend"


# ── Retirer ──────────────────────────────────────────────────────────────────


def test_le_bailleur_retire_un_locataire_sans_bail(session):
    loc, (proprio,), logement, parking = _situation(session, bail_parking=False)
    (vu,) = retour.mes_locataires_sans_bail(proprio, session)
    assert (vu.lot_id, vu.locataire_id) == (parking.id, loc.id), "le bail se termine, lui"
    data = retour.RetraitLot(commentaire="Parking gardé")
    etranger = compte(session, prefixe="autre")
    for user, lot, qui, attendu in (
        (etranger, parking, loc, 403),
        (loc, parking, loc, 403),
        (proprio, parking, etranger, 404),
        (proprio, logement, loc, 404),
    ):
        appel = lambda u=user, lo=lot, q=qui: retour.retirer_un_locataire(  # noqa: E731
            REQ, lo.id, q.id, data, u, session
        )
        assert refus_leve(appel)[0] == attendu
    retour.retirer_un_locataire(REQ, parking.id, loc.id, data, proprio, session)
    assert set(lots_loues(session, loc.id)) == {logement.id}
    (servi,) = retour.mes_lots_rendus(loc, session)
    (ligne,) = servi.historique
    assert (ligne.texte, ligne.commentaire) == ("Lot retiré au locataire", "Parking gardé")
    assert lots_ecartes(session, loc.id) == {parking.id}, "il ne revient pas d'office"


def test_un_lot_ecarte_n_est_plus_propose(session, monkeypatch):
    from app.utils import rattachement_locataire as module

    loc = compte(session, prefixe="loc", statut=StatutUtilisateur.locataire)
    lots = [lot_neuf(session, n) for n in ("490", "491")]
    for lot in lots:
        lot.type = "parking"
        session.add(lot)
    session.commit()
    monkeypatch.setattr(module, "lots_du_nom", lambda _s: lambda _n: {x.id for x in lots})
    assert len(module.lots_proposes(loc, session)["parking"]) == 2
    session.add(GesteBail(lot_id=lots[0].id, geste="retire", locataire_id=loc.id))
    session.commit()
    assert module.lots_proposes(loc, session)["parking"] == [lots[1]]


def test_terminer_un_bail_eteint_aussi_le_lien_du_locataire(session):
    """Sinon le locataire parti restait « locataire du lot », donc porteur de ses badges."""
    loc, (proprio,), logement, parking = _situation(session, bail_parking=True)
    lier_locataire(session, loc.id, [parking])
    #  Le conjoint, rattaché au même lot, n'est pas parti.
    conjoint = compte(session, prefixe="conjoint")
    lier_locataire(session, conjoint.id, [parking])
    session.commit()
    bail = session.exec(select(LocationBail).where(LocationBail.lot_id == parking.id)).one()
    terminer_bail(bail.id, BailTerminer(), proprio, session)
    actifs = select(UserLot.user_id).where(
        UserLot.lot_id == parking.id,
        UserLot.type_lien == TypeLien.locataire,
        UserLot.actif == True,  # noqa: E712
    )
    assert session.exec(actifs).all() == [conjoint.id]


# ── Commenter, relire, effacer ───────────────────────────────────────────────


def test_seules_les_parties_commentent(session):
    loc, (proprio,), logement, _parking = _situation(session, bail_parking=True)
    bail = session.exec(select(LocationBail).where(LocationBail.lot_id == logement.id)).one()
    dire = retour.CommentaireBail(commentaire="Vu")
    etranger, cs = compte(session, prefixe="autre"), conseil(session)
    assert (
        refus_leve(lambda: retour.commenter_en_locataire(REQ, bail.id, dire, etranger, session))[0]
        == 403
    )
    assert (
        refus_leve(lambda: retour.commenter_en_bailleur(REQ, bail.id, dire, etranger, session))[0]
        == 403
    )
    retour.commenter_en_locataire(REQ, bail.id, dire, loc, session)
    retour.commenter_en_bailleur(REQ, bail.id, dire, proprio, session)
    retour.commenter_en_conseil(REQ, bail.id, dire, cs, session)
    lues = historique_du_locataire(bail.id, loc, session)
    assert [x.commentaire for x in lues] == ["Vu"] * 3
    auteurs = session.exec(select(GesteBail.acteur_id).order_by(GesteBail.id)).all()
    assert auteurs == [loc.id, proprio.id, cs.id]


@pytest.mark.parametrize("texte", ["", "   ", "x" * 501])
def test_un_commentaire_vide_ou_trop_long_est_refuse(texte):
    with pytest.raises(ValidationError):
        retour.CommentaireBail(commentaire=texte)


def test_un_bailleur_ne_lit_pas_ce_qui_s_est_fait_avant_lui(session):
    loc, (proprio,), _logement, parking = _situation(session, bail_parking=False)
    _rendre(session, loc, parking)
    lien = session.exec(
        select(UserLot).where(UserLot.user_id == proprio.id, UserLot.lot_id == parking.id)
    ).one()
    lien.actif = False
    session.add(lien)
    acheteur = compte(session, prefixe="acheteur")
    rattacher_au_lot(session, acheteur, parking, TypeLien.propriétaire)
    assert retour.lots_rendus_au_bailleur(acheteur, session) == []
    assert retour.lots_rendus_au_bailleur(proprio, session) == []


def test_un_geste_sans_bail_s_efface_trois_ans_apres(session):
    session.add(GesteBail(lot_id=1, geste="retire", le=datetime(2026, 12, 1, 9)))
    session.commit()
    assert purger_historique_bail(session, date(2029, 11, 30)) == 0
    assert purger_historique_bail(session, date(2029, 12, 1)) == 1


def test_un_geste_d_une_version_plus_recente_se_lit(session):
    """Après un retour arrière par image : un libellé neutre, l'auteur et la date, jamais une 500."""
    _loc, (proprio,), logement, _parking = _situation(session, bail_parking=True)
    bail = session.exec(select(LocationBail).where(LocationBail.lot_id == logement.id)).one()
    session.add(
        GesteBail(
            bail_id=bail.id,
            lot_id=logement.id,
            geste="geste_a_venir",
            changements='[{"champ": "champ_a_venir", "avant": null, "apres": "x"}]',
            acteur_id=proprio.id,
        )
    )
    session.commit()
    ligne = historique_du_bailleur(bail.id, proprio, session)[0]
    assert (ligne.texte, ligne.precisions) == ("Autre geste", [])
    assert ligne.auteur and ligne.le
