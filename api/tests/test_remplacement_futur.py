"""Un arrivant enregistré d'avance attend le départ de l'ancien (#4132).

Ni lot ni badge avant ce jour, ni avant sa propre entrée ; tout, le jour dit. Les règles se
lisent par `porteurs` et `lots_loues`, comme dans `test_sortie_future`. Personnes fictives.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.bailleur import GesteBail, LocationBail, StatutBail
from app.models.core import TypeLien
from app.routers.admin.fiches_assemblage import _baux_en_cours
from app.routers.bailleur.acces import TransfertAccesIn, recuperer_acces, transferer_acces
from app.routers.bailleur.arrivants import (
    ArrivantCreate,
    corriger_arrivant,
    enregistrer_arrivant,
    terminer_arrivant,
)
from app.routers.bailleur.commun import BailTerminer, BailUpdate
from app.routers.bailleur.vue_locataire import mes_locations, mon_bail
from app.utils import fin_de_bail
from app.utils.export_imports import _locataires_par_lot
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.porteurs_acces import porteurs
from app.utils.rattachement_bailleur import rattacher_au_bailleur
from app.utils.rattachement_locataire import delier_locataire, rattacher_lots_declares
from app.utils.retour_lot import lots_loues
from tests.aides_location import (
    en_main,
    gestes_traces,
    lot_neuf,
    rattacher_au_lot,
    vigik_du_lot,
)
from tests.aides_sortie_future import (
    AUJOURD_HUI,
    DEPART,
    LENDEMAIN,
    REQUETE,
    a_tout,
    fixture_le,  # noqa: F401 — la fixture `le`
    fixture_loue,  # noqa: F401 — la fixture `loue`
    locataire_inscrit,
    saisir_arrivant,
    terminer_le_bail,
)


def _remplacer(session, s, entree=DEPART, nom="Nouveau"):
    nouveau = locataire_inscrit(session, nom)
    (bail,) = saisir_arrivant(session, s.cs, [s.lot], nouveau, entree)
    return nouveau, bail


def test_l_arrivant_n_a_rien_avant_le_depart_de_l_ancien(session, le, loue):
    importe = vigik_du_lot(session, loue.lot, "S-42", chez_locataire=True)
    nouveau, attendu = _remplacer(session, loue)
    session.refresh(loue.bail)
    assert (loue.bail.statut, loue.bail.date_sortie_reelle) == (StatutBail.en_cours_sortie, DEPART)
    for jour in (AUJOURD_HUI, DEPART - timedelta(days=1)):
        le(jour)
        fin_de_bail.eteindre_les_baux_echus(session)
        for badge in (loue.badge, importe):
            assert a_tout(session, loue.ancien, loue.lot, badge)
            assert not a_tout(session, nouveau, loue.lot, badge)
        assert mon_bail(nouveau, session) is None
        assert mes_locations(nouveau, session) == []
        assert mon_bail(loue.ancien, session).id == loue.bail.id

    #  Le jour dit, les deux se croisent : l'un déménage, l'autre emménage.
    le(DEPART)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    for badge in (loue.badge, importe):
        assert a_tout(session, loue.ancien, loue.lot, badge)
        assert a_tout(session, nouveau, loue.lot, badge)
    assert mon_bail(nouveau, session).id == attendu.id
    assert en_main(session, loue.badge) == (True, loue.bail.id, loue.ancien.id)

    le(LENDEMAIN)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 1
    for badge in (loue.badge, importe):
        assert not a_tout(session, loue.ancien, loue.lot, badge)
        assert a_tout(session, nouveau, loue.lot, badge)
        assert en_main(session, badge) == (True, attendu.id, nouveau.id)
    assert mon_bail(nouveau, session).id == attendu.id


def test_le_depart_au_jour_dit_vaut_le_remplacement_du_jour(session, le, loue):
    """La même situation par les deux voies : l'état final est le même."""

    def etat():
        baux = session.exec(select(LocationBail).order_by(LocationBail.id)).all()
        return (
            [(b.statut, b.date_sortie_reelle, b.locataire_id) for b in baux],
            en_main(session, loue.badge),
            [g[0] for g in gestes_traces(session, loue.badge)],
            liens_actifs_de(session, loue.ancien.id),
        )

    nouveau, attendu = _remplacer(session, loue)
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    par_la_tache = etat()
    #  On remet tout en l'état d'avant, et l'on remplace le jour même.
    session.delete(attendu)
    loue.bail.statut, loue.bail.date_sortie_reelle = StatutBail.actif, None
    for geste in session.exec(select(GesteBail)).all():
        session.delete(geste)
    session.commit()
    rattacher_au_lot(session, loue.ancien, loue.lot, TypeLien.locataire)
    loue.badge.bail_id, loue.badge.user_id = loue.bail.id, loue.ancien.id
    session.add(loue.badge)
    session.commit()
    saisir_arrivant(session, loue.cs, [loue.lot], nouveau, DEPART)
    baux, main, gestes, liens = etat()
    assert (baux, main[0], main[2], liens) == (
        par_la_tache[0],
        par_la_tache[1][0],
        par_la_tache[1][2],
        par_la_tache[3],
    )
    assert gestes == [*par_la_tache[2], "rendu", "remis"]


def test_parti_plus_tot_l_arrivant_attend_encore_son_entree(session, le, loue):
    """L'ancien quitte le lot avant l'heure : ses badges reviennent au bailleur, et l'arrivant
    n'a le lot qu'à sa date."""
    nouveau, _ = _remplacer(session, loue)
    le(AUJOURD_HUI + timedelta(days=5))
    terminer_le_bail(session, loue, None)
    assert en_main(session, loue.badge) == (False, None, loue.bailleur.id)
    assert loue.lot.id not in lots_loues(session, nouveau.id)
    le(DEPART)
    assert loue.lot.id in lots_loues(session, nouveau.id)


def test_l_ancien_deja_sur_le_depart_garde_sa_date(session, le, loue):
    """Sortie enregistrée au 20, arrivée au 31 : l'arrivée ne retient pas l'ancien."""
    avant = date(2027, 3, 20)
    terminer_le_bail(session, loue, avant)
    nouveau, _ = _remplacer(session, loue)
    session.refresh(loue.bail)
    assert loue.bail.date_sortie_reelle == avant
    le(avant + timedelta(days=1))
    assert fin_de_bail.eteindre_les_baux_echus(session) == 1
    assert not a_tout(session, nouveau, loue.lot, loue.badge)


def test_saisi_le_jour_du_depart_l_arrivant_attend_encore_son_entree(session, le, loue):
    """L'ancien part aujourd'hui ; le conseil saisit ce jour-là l'arrivant de la semaine suivante."""
    terminer_le_bail(session, loue, DEPART)
    le(DEPART)
    entree = DEPART + timedelta(days=7)
    nouveau, _ = _remplacer(session, loue, entree)
    le(LENDEMAIN)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 1
    assert not a_tout(session, loue.ancien, loue.lot, loue.badge)
    assert loue.lot.id not in lots_loues(session, nouveau.id)
    le(entree)
    assert loue.lot.id in lots_loues(session, nouveau.id)


def test_le_depart_et_l_arrivee_ne_se_chevauchent_pas(session, loue):
    """Repousser le départ après l'arrivée, ou avancer l'arrivée avant le départ : refusé."""
    _, attendu = _remplacer(session, loue)
    with pytest.raises(HTTPException) as refus:
        terminer_le_bail(session, loue, LENDEMAIN)
    assert refus.value.status_code == 409
    for avant in (DEPART - timedelta(days=1), None):
        with pytest.raises(HTTPException) as refus:
            corriger_arrivant(REQUETE, attendu.id, BailUpdate(date_entree=avant), loue.cs, session)
        assert refus.value.status_code == 409
    session.rollback()
    #  Plus tard, l'arrivée se décale ; et le départ aussi, jusqu'à elle.
    tard = LENDEMAIN + timedelta(days=5)
    corriger_arrivant(REQUETE, attendu.id, BailUpdate(date_entree=tard), loue.cs, session)
    assert terminer_le_bail(session, loue, tard).date_sortie_reelle == tard


def test_un_badge_ne_se_remet_pas_a_qui_attend(session, loue):
    libre = vigik_du_lot(session, loue.lot, "S-43")
    importe = vigik_du_lot(session, loue.lot, "S-44", chez_locataire=True)
    _, attendu = _remplacer(session, loue)
    with pytest.raises(HTTPException) as refus:
        transferer_acces(attendu.id, TransfertAccesIn(vigik_ids=[libre.id]), loue.bailleur, session)
    assert refus.value.status_code == 400
    #  Ceux que l'ancien tient, le second sans bail, ne se reprennent pas par le bail de l'arrivant.
    recuperer_acces(attendu.id, TransfertAccesIn(), loue.bailleur, session)
    for badge in (loue.badge, importe):
        assert a_tout(session, loue.ancien, loue.lot, badge)


def test_mettre_fin_au_bail_qui_attend_ne_prend_rien_a_l_ancien(session, loue):
    importe = vigik_du_lot(session, loue.lot, "S-45", chez_locataire=True)
    _, attendu = _remplacer(session, loue)
    terminer_arrivant(attendu.id, BailTerminer(), loue.cs, session)
    for badge in (loue.badge, importe):
        assert a_tout(session, loue.ancien, loue.lot, badge)
    assert gestes_traces(session, importe) == []


def test_un_seul_arrivant_attendu_par_lot(session, loue):
    _remplacer(session, loue)
    avant = len(session.exec(select(LocationBail)).all())
    with pytest.raises(HTTPException) as refus:
        _remplacer(session, loue, nom="Mercier")
    assert refus.value.status_code == 409
    session.rollback()
    assert len(session.exec(select(LocationBail)).all()) == avant


def test_la_meme_personne_ressaisie_ne_perd_rien(session, le, loue):
    """Le conseil ressaisit le locataire en place pour un nouveau bail au 31."""
    declare = vigik_du_lot(session, loue.lot, "S-48", chez_locataire=True, user_id=loue.ancien.id)
    (suivant,) = saisir_arrivant(session, loue.cs, [loue.lot], loue.ancien, DEPART)
    #  Le bail qui attend n'adopte rien d'avance, même à la même personne.
    assert en_main(session, declare) == (True, None, loue.ancien.id)
    for jour in (AUJOURD_HUI, DEPART, LENDEMAIN):
        le(jour)
        fin_de_bail.eteindre_les_baux_echus(session)
        for badge in (loue.badge, declare):
            assert a_tout(session, loue.ancien, loue.lot, badge)
    assert en_main(session, declare) == (True, suivant.id, loue.ancien.id)


def test_logement_et_parking_quittes_le_meme_jour_suivent_chacun_leur_lot(session, le, loue):
    """La télécommande du parking, remise avec le logement, va à qui reprend le PARKING."""
    parking = lot_neuf(session, "44")
    parking.type = "parking"
    session.add(parking)
    (du_parking,) = saisir_arrivant(session, loue.cs, [parking], loue.ancien)
    badge = vigik_du_lot(session, parking, "S-46", chez_locataire=True, bail_id=loue.bail.id)
    au_logement, _ = _remplacer(session, loue)
    au_parking = locataire_inscrit(session, "Mercier")
    saisir_arrivant(session, loue.cs, [parking], au_parking, DEPART)
    le(LENDEMAIN)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 2
    assert a_tout(session, au_logement, loue.lot, loue.badge)
    assert a_tout(session, au_parking, parking, badge)
    assert au_logement.id not in porteurs(session, badge)


@pytest.mark.parametrize("nom, attendu_a_lui", [("Nouveau", True), ("Inconnu", False)])
def test_inscrit_avant_son_entree_l_arrivant_rejoint_son_bail_pas_le_lot(
    session, le, loue, nom, attendu_a_lui
):
    """Deux locataires sans compte se suivent chez le même bailleur : celui qui s'inscrit en le
    nommant rejoint le bail à SON nom, et un autre n'en reçoit aucun."""
    loue.bail.locataire_id, loue.bail.locataire_nom = None, "Ancien"
    for lien in liens_actifs_de(session, loue.ancien.id):
        session.delete(lien)
    session.commit()
    saisie = ArrivantCreate(lot_ids=[loue.lot.id], locataire_nom="Nouveau", date_entree=DEPART)
    (servi,) = enregistrer_arrivant(REQUETE, saisie, loue.cs, session)
    inscrit = locataire_inscrit(session, nom)
    inscrit.nom_proprietaire = "Durandal"
    session.add(inscrit)
    session.commit()

    assert rattacher_au_bailleur(inscrit, session) == int(attendu_a_lui)
    session.commit()
    rejoint = session.get(LocationBail, servi.id).locataire_id
    assert rejoint == (inscrit.id if attendu_a_lui else None)
    assert not a_tout(session, inscrit, loue.lot, loue.badge)


def test_declarer_un_lot_ou_l_on_est_attendu_ne_le_donne_pas(session, le, loue):
    """Le conseil l'a saisi au 31 ; il s'inscrit le 5 et déclare son logement."""
    importe = vigik_du_lot(session, loue.lot, "S-47", chez_locataire=True)
    saisie = ArrivantCreate(lot_ids=[loue.lot.id], locataire_nom="Nouveau", date_entree=DEPART)
    (servi,) = enregistrer_arrivant(REQUETE, saisie, loue.cs, session)
    inscrit = locataire_inscrit(session, "Nouveau")
    rattacher_lots_declares(inscrit, [loue.lot], session)
    session.commit()
    assert session.get(LocationBail, servi.id).locataire_id == inscrit.id
    for badge in (loue.badge, importe):
        assert not a_tout(session, inscrit, loue.lot, badge)
        assert a_tout(session, loue.ancien, loue.lot, badge)
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    assert a_tout(session, inscrit, loue.lot, importe)
    #  Et ce qui se lit PAR le lot (ses bâtiments, ce qui le dessert), comme sur un lot libre.
    assert [lien.lot_id for lien in liens_actifs_de(session, inscrit.id)] == [loue.lot.id]


@pytest.mark.parametrize(
    ("depart", "entree"),
    [
        (DEPART, DEPART),  # ils se croisent
        (AUJOURD_HUI + timedelta(days=5), DEPART),  # l'ancien parti plus tôt
        (DEPART, DEPART + timedelta(days=7)),  # le lot vide une semaine
    ],
)
def test_inscrit_pendant_l_attente_il_a_le_lot_des_son_jour_d_entree(
    session, le, loue, depart, entree
):
    """Son lien au lot — ce qui se lit PAR le lot — ne dépend pas du jour où l'ancien s'éteint."""
    saisie = ArrivantCreate(lot_ids=[loue.lot.id], locataire_nom="Nouveau", date_entree=entree)
    enregistrer_arrivant(REQUETE, saisie, loue.cs, session)
    terminer_le_bail(session, loue, depart)
    inscrit = locataire_inscrit(session, "Nouveau")
    rattacher_lots_declares(inscrit, [loue.lot], session)
    session.commit()

    def ses_lots(jour):
        le(jour)
        fin_de_bail.eteindre_les_baux_echus(session)
        return [lien.lot_id for lien in liens_actifs_de(session, inscrit.id)]

    assert ses_lots(entree - timedelta(days=1)) == []
    assert ses_lots(entree) == [loue.lot.id]
    assert ses_lots(entree + timedelta(days=1)) == [loue.lot.id]
    #  Le conseil le lui retire à la main : aucun passage ne le lui rend.
    for lien in liens_actifs_de(session, inscrit.id):
        session.delete(lien)
    session.commit()
    assert ses_lots(entree + timedelta(days=2)) == []


@pytest.mark.parametrize("retard", [0, 9])
def test_une_extinction_en_retard_fait_entrer_l_arrivant(session, le, loue, retard):
    nouveau, _ = _remplacer(session, loue)
    le(LENDEMAIN + timedelta(days=retard))
    fin_de_bail.eteindre_les_baux_echus(session)
    assert [lien.lot_id for lien in liens_actifs_de(session, nouveau.id)] == [loue.lot.id]


@pytest.mark.parametrize("depart", [DEPART, AUJOURD_HUI + timedelta(days=5)])
@pytest.mark.parametrize("apres", [0, 1, 9])
def test_inscrit_a_son_entree_ou_apres_il_a_le_lot_aussitot(session, le, loue, depart, apres):
    """Rien n'attend la tâche : il déclare son logement, le lot est à lui — même le jour du
    croisement, où l'ancien n'est pas encore éteint."""
    saisie = ArrivantCreate(lot_ids=[loue.lot.id], locataire_nom="Nouveau", date_entree=DEPART)
    enregistrer_arrivant(REQUETE, saisie, loue.cs, session)
    terminer_le_bail(session, loue, depart)
    le(DEPART + timedelta(days=apres))
    inscrit = locataire_inscrit(session, "Nouveau")
    rattacher_lots_declares(inscrit, [loue.lot], session)
    session.commit()
    assert [lien.lot_id for lien in liens_actifs_de(session, inscrit.id)] == [loue.lot.id]
    fin_de_bail.eteindre_les_baux_echus(session)
    assert [lien.lot_id for lien in liens_actifs_de(session, inscrit.id)] == [loue.lot.id]


def test_terminer_un_bail_ne_fait_entrer_personne_ailleurs(session, le, loue):
    """Le jour où un autre arrivant entre, terminer CE bail ne pose de lien que sur ce lot."""
    nouveau, _ = _remplacer(session, loue)
    autre = lot_neuf(session, "42")
    (bail,) = saisir_arrivant(session, loue.cs, [autre], locataire_inscrit(session, "Second"))
    le(DEPART)
    fin_de_bail.mettre_fin(session, bail, DEPART, loue.cs)
    session.commit()
    assert liens_actifs_de(session, nouveau.id) == []


def test_un_passage_manque_se_rattrape_le_lendemain(session, le, loue):
    """L'ancien parti plus tôt : seul le jour de l'entrée fait entrer l'arrivant."""
    nouveau, _ = _remplacer(session, loue)
    le(AUJOURD_HUI + timedelta(days=5))
    terminer_le_bail(session, loue, None)
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    assert [lien.lot_id for lien in liens_actifs_de(session, nouveau.id)] == [loue.lot.id]


def test_le_passage_ne_touche_pas_au_bail_qui_ne_suit_personne(session, le, loue):
    """Un lot libre : son arrivant n'attendait aucun départ."""
    libre, seul = lot_neuf(session, "42"), locataire_inscrit(session, "Second")
    saisir_arrivant(session, loue.cs, [libre], seul, DEPART)
    le(DEPART)
    fin_de_bail.eteindre_les_baux_echus(session)
    assert liens_actifs_de(session, seul.id) == []


def test_un_remplacement_d_avant_reste_comme_il_est(session, le, loue):
    """L'ancien geste terminait tout de suite, à une date à venir, et donnait tout à l'arrivant :
    le déploiement ne le lui reprend pas."""
    nouveau = locataire_inscrit(session, "Nouveau")
    loue.bail.statut, loue.bail.date_sortie_reelle = StatutBail.termine, DEPART
    herite = LocationBail(lot_id=loue.lot.id, locataire_id=nouveau.id, date_entree=DEPART)
    herite.cree_le = datetime(2027, 3, 1, 9, 0)
    session.add(herite)
    session.flush()
    loue.badge.bail_id, loue.badge.user_id = herite.id, nouveau.id
    delier_locataire(session, loue.ancien.id, loue.lot.id)
    session.commit()
    for jour in (AUJOURD_HUI, DEPART, LENDEMAIN):
        le(jour)
        fin_de_bail.eteindre_les_baux_echus(session)
        assert a_tout(session, nouveau, loue.lot, loue.badge)


def test_la_fiche_du_lot_et_l_export_nomment_qui_est_la(session, loue):
    _remplacer(session, loue)
    assert _baux_en_cours(session, [loue.lot.id])[loue.lot.id].id == loue.bail.id
    noms, _ = _locataires_par_lot(session)
    assert "Ancien".lower() in noms[loue.lot.id].lower()
    assert "Nouveau".lower() not in noms[loue.lot.id].lower()


def test_deux_baux_en_cours_sans_sortie_ont_tous_deux_le_lot(session, le, loue):
    """Inchangé : attendre, c'est attendre une SORTIE — pas suivre un autre bail."""
    second = locataire_inscrit(session, "Second")
    session.add(LocationBail(lot_id=loue.lot.id, locataire_id=second.id, date_entree=DEPART))
    session.commit()
    for personne in (loue.ancien, second):
        assert a_tout(session, personne, loue.lot, loue.badge)


def test_un_bail_sans_date_d_entree_n_attend_personne(session, le, loue):
    """Repris d'avant l'application, à côté d'un locataire dont la sortie s'enregistre."""
    second = locataire_inscrit(session, "Second")
    session.add(LocationBail(lot_id=loue.lot.id, locataire_id=second.id, date_entree=None))
    session.commit()
    terminer_le_bail(session, loue, DEPART)
    assert loue.lot.id in lots_loues(session, second.id)
