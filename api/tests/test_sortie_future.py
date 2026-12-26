"""Une date de sortie à venir n'éteint les accès que ce jour-là (#4132).

- « Terminer » pour plus tard : le locataire garde lot, badges et coordonnées ; le jour dit, la
  tâche fait exactement ce que ferait un « Terminer » de ce jour-là ;
- le remplaçant attend : ni lot ni badge avant le départ de l'ancien, ni avant sa propre entrée ;
- `date_sortie_prevue`, même dépassée, n'éteint rien ;
- le lot que le LOCATAIRE rend revient tout de suite, comme avant (#4055).

« Qui porte ce badge ? » se lit par `porteurs`, « qui a ce lot ? » par `lots_loues` : les règles
que l'application applique, pas les champs. Personnes et codes fictifs.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.bailleur import GesteBail, LocationBail, MotifRetour, StatutBail
from app.routers.bailleur.arrivants import (
    ArrivantCreate,
    annuler_sortie_d_arrivant,
    corriger_arrivant,
    enregistrer_arrivant,
    terminer_arrivant,
)
from app.routers.bailleur.baux import (
    annuler_sortie_du_bail,
    creer_bail_multi,
    get_bail,
    supprimer_bail,
)
from app.routers.bailleur.commun import BailCreateMulti, BailTerminer, BailUpdate
from app.routers.bailleur.retour import RetourLot, rendre_un_lot
from app.utils import fin_de_bail
from app.utils.historique_bail import lignes
from app.utils.historique_bail_phrases import precisions, titre
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.retour_lot import lots_loues
from tests.aides_base import compte
from tests.aides_location import (
    conseil,
    en_main,
    gestes_traces,
    lot_neuf,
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
from tests.conftest import requete_de_test

# ── La sortie, seule ────────────────────────────────────────────────────────


@pytest.mark.parametrize("par", ["bailleur", "conseil"])
def test_le_jour_dit_il_a_encore_tout_le_lendemain_plus_rien(session, le, loue, par):
    servi = terminer_le_bail(session, loue, DEPART, par)
    #  Le contrat des apps publiées : la réponse est un bail en cours, sa sortie écrite.
    assert (servi.statut, servi.date_sortie_reelle) == (StatutBail.en_cours_sortie, DEPART)

    for jour in (AUJOURD_HUI, DEPART):
        le(jour)
        assert fin_de_bail.eteindre_les_baux_echus(session) == 0
        assert a_tout(session, loue.ancien, loue.lot, loue.badge), jour
    assert en_main(session, loue.badge) == (True, loue.bail.id, loue.ancien.id)

    le(LENDEMAIN)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 1
    assert not a_tout(session, loue.ancien, loue.lot, loue.badge)
    assert liens_actifs_de(session, loue.ancien.id) == []
    session.refresh(loue.bail)
    assert (loue.bail.statut, loue.bail.date_sortie_reelle) == (StatutBail.termine, DEPART)


@pytest.mark.parametrize("jour", [AUJOURD_HUI, AUJOURD_HUI - timedelta(days=9), None])
def test_du_jour_ou_passee_la_date_eteint_tout_de_suite(session, loue, jour):
    servi = terminer_le_bail(session, loue, jour)
    assert (servi.statut, servi.date_sortie_reelle) == (StatutBail.termine, jour or AUJOURD_HUI)
    assert not a_tout(session, loue.ancien, loue.lot, loue.badge)


def test_les_coordonnees_restent_jusqu_au_depart(session, le):
    """Sans compte, le courriel et le téléphone sont au bail : on joint encore qui est là."""
    cs, lot = conseil(session), lot_neuf(session, "42")
    saisie = ArrivantCreate(
        lot_ids=[lot.id],
        locataire_nom="Mercier",
        locataire_email="odile@exemple.test",
        locataire_telephone="0102030405",
    )
    (servi,) = enregistrer_arrivant(REQUETE, saisie, cs, session)
    terminer_arrivant(servi.id, BailTerminer(date_sortie_reelle=DEPART), cs, session)
    bail = session.get(LocationBail, servi.id)
    assert bail.locataire_email == "odile@exemple.test"
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    session.refresh(bail)
    assert (bail.locataire_email, bail.locataire_telephone) == (None, None)
    assert bail.locataire_nom == "Mercier"


def test_un_passage_manque_se_rattrape_et_ne_se_rejoue_pas(session, le, loue):
    terminer_le_bail(session, loue, DEPART)
    le(DEPART + timedelta(days=3))
    assert fin_de_bail.eteindre_les_baux_echus(session) == 1
    session.refresh(loue.bail)
    assert loue.bail.date_sortie_reelle == DEPART  # la sienne, pas celle du passage
    traces = gestes_traces(session, loue.badge)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    assert gestes_traces(session, loue.badge) == traces


def test_une_sortie_prevue_depassee_n_eteint_rien(session, le, loue):
    corriger_arrivant(
        REQUETE, loue.bail.id, BailUpdate(date_sortie_prevue=DEPART), loue.cs, session
    )
    le(DEPART + timedelta(days=60))
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    assert a_tout(session, loue.ancien, loue.lot, loue.badge)


def test_la_date_se_change_et_le_depart_s_avance(session, le, loue):
    """« Terminer » de nouveau : une autre date la remplace, le jour même éteint tout."""
    terminer_le_bail(session, loue, DEPART)
    plus_tard = DEPART + timedelta(days=10)
    assert terminer_le_bail(session, loue, plus_tard).date_sortie_reelle == plus_tard
    le(DEPART)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    assert terminer_le_bail(session, loue, None).statut == StatutBail.termine
    assert not a_tout(session, loue.ancien, loue.lot, loue.badge)


def test_l_historique_dit_qui_a_enregistre_la_sortie_et_quand_elle_a_eu_lieu(session, le, loue):
    terminer_le_bail(session, loue, DEPART)
    terminer_le_bail(session, loue, DEPART)  # la même : rien de plus
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    gestes = session.exec(
        select(GesteBail).where(GesteBail.bail_id == loue.bail.id).order_by(GesteBail.id)
    ).all()
    dites = [
        (g.acteur_id, titre(ligne, "fr"), precisions(ligne, "fr"))
        for g in gestes[1:]
        for ligne in lignes([g], [])
    ]
    assert dites == [
        (loue.bailleur.id, "Bail corrigé", ["Date de sortie : — → 31/03/2027"]),
        (None, "Bail terminé", ["Date de sortie : 31/03/2027"]),
    ]


def test_le_locataire_qui_rend_son_lot_le_rend_tout_de_suite(session, loue):
    """#4055, inchangé — même quand sa sortie était enregistrée pour plus tard."""
    cave = lot_neuf(session, "43")
    cave.type = "cave"
    session.add(cave)
    (bail_cave,) = saisir_arrivant(session, loue.cs, [cave], loue.ancien)
    terminer_arrivant(bail_cave.id, BailTerminer(date_sortie_reelle=DEPART), loue.cs, session)
    assert cave.id in lots_loues(session, loue.ancien.id)

    parole = RetourLot(motif=MotifRetour.rendu)
    rendre_un_lot(requete_de_test("/bailleur"), cave.id, parole, loue.ancien, session)
    session.refresh(bail_cave)
    assert (bail_cave.statut, bail_cave.date_sortie_reelle) == (StatutBail.termine, AUJOURD_HUI)
    assert cave.id not in lots_loues(session, loue.ancien.id)


# ── Le bailleur, et les lots libres ─────────────────────────────────────────


def test_le_bailleur_prepare_le_bail_suivant_quand_la_sortie_est_enregistree(session, le, loue):
    """« Terminer » pour le 31, puis « + Créer un bail » : possible avant, possible encore."""
    suivant = locataire_inscrit(session, "Suivant")

    def creer(entree):
        corps = BailCreateMulti(lot_ids=[loue.lot.id], locataire_id=suivant.id, date_entree=entree)
        return creer_bail_multi(requete_de_test("/bailleur"), corps, loue.bailleur, session)

    with pytest.raises(HTTPException) as refus:
        creer(DEPART)
    assert refus.value.status_code == 409
    terminer_le_bail(session, loue, DEPART)
    for trop_tot in (DEPART - timedelta(days=1), None):
        with pytest.raises(HTTPException) as refus:
            creer(trop_tot)
        assert refus.value.status_code == 409, trop_tot
    creer(DEPART)
    assert a_tout(session, loue.ancien, loue.lot, loue.badge)
    assert not a_tout(session, suivant, loue.lot, loue.badge)
    le(LENDEMAIN)
    fin_de_bail.eteindre_les_baux_echus(session)
    assert a_tout(session, suivant, loue.lot, loue.badge)


def test_sur_un_lot_libre_une_entree_a_venir_n_attend_personne(session, le):
    """Inchangé : le bailleur d'un lot vide y prépare l'arrivée comme il veut."""
    cs, lot = conseil(session), lot_neuf(session, "45")
    futur = locataire_inscrit(session, "Futur")
    saisir_arrivant(session, cs, [lot], futur, DEPART)
    assert lot.id in lots_loues(session, futur.id)


def test_un_bail_en_cours_de_sortie_se_lit_par_la_route_des_apps(session, loue):
    """Le contrat fige les champs : la même forme qu'un bail en cours, la date en plus."""
    terminer_le_bail(session, loue, DEPART)
    servi = get_bail(loue.bail.id, loue.bailleur, session).model_dump(mode="json")
    assert (servi["statut"], servi["date_sortie_reelle"]) == ("en_cours_sortie", "2027-03-31")


# ── Annuler la sortie ───────────────────────────────────────────────────────


def _annuler(session, s, par="bailleur"):
    if par == "bailleur":
        return annuler_sortie_du_bail(s.bail.id, s.bailleur, session)
    return annuler_sortie_d_arrivant(s.bail.id, s.cs, session)


@pytest.mark.parametrize("par", ["bailleur", "conseil"])
def test_annulee_avant_le_jour_la_sortie_n_eteint_plus_rien(session, le, loue, par):
    terminer_le_bail(session, loue, DEPART, par)
    le(DEPART - timedelta(days=1))
    servi = _annuler(session, loue, par)
    assert (servi.statut, servi.date_sortie_reelle) == (StatutBail.actif, None)
    le(DEPART + timedelta(days=1))
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    assert a_tout(session, loue.ancien, loue.lot, loue.badge)
    trace = session.exec(select(GesteBail).order_by(GesteBail.id.desc())).first()
    assert precisions(lignes([trace], [])[0], "fr") == ["Date de sortie : 31/03/2027 → —"]
    assert trace.acteur_id == (loue.bailleur if par == "bailleur" else loue.cs).id


def test_rien_a_annuler_sans_sortie_a_venir(session, le, loue):
    """Ni sans sortie enregistrée, ni le jour venu — même si la tâche n'est pas encore passée —,
    ni sur un bail terminé."""

    def refuse():
        with pytest.raises(HTTPException) as refus:
            _annuler(session, loue)
        assert refus.value.status_code == 409

    refuse()
    terminer_le_bail(session, loue, DEPART)
    le(DEPART)
    refuse()
    fin_de_bail.eteindre_les_baux_echus(session)
    refuse()


def test_un_autre_bailleur_n_annule_pas(session, loue):
    terminer_le_bail(session, loue, DEPART)
    etranger = compte(session, nom="Durand", statut="copropriétaire_bailleur")
    with pytest.raises(HTTPException) as refus:
        annuler_sortie_du_bail(loue.bail.id, etranger, session)
    assert refus.value.status_code in (403, 404)
    session.refresh(loue.bail)
    assert loue.bail.date_sortie_reelle == DEPART


def _attendu(session, s, entree=DEPART):
    (attendu,) = saisir_arrivant(
        session, s.cs, [s.lot], locataire_inscrit(session, "Nouveau"), entree
    )
    return attendu


def test_un_arrivant_attendu_empeche_d_annuler(session, loue):
    _attendu(session, loue)
    with pytest.raises(HTTPException) as refus:
        _annuler(session, loue)
    assert refus.value.status_code == 409
    session.refresh(loue.bail)
    assert loue.bail.date_sortie_reelle == DEPART


@pytest.mark.parametrize("jour", [AUJOURD_HUI, DEPART])
def test_l_arrivant_supprime_emporte_la_sortie_qu_il_avait_ecrite(session, le, loue, jour):
    """Saisi par erreur — et vu le jour même de son entrée, encore."""
    attendu = _attendu(session, loue)
    le(jour)
    supprimer_bail(attendu.id, loue.cs, session)
    session.refresh(loue.bail)
    assert (loue.bail.statut, loue.bail.date_sortie_reelle) == (StatutBail.actif, None)
    le(LENDEMAIN)
    assert fin_de_bail.eteindre_les_baux_echus(session) == 0
    assert a_tout(session, loue.ancien, loue.lot, loue.badge)


@pytest.mark.parametrize("avant", [DEPART, DEPART + timedelta(days=20)])
def test_la_sortie_d_avant_l_arrivant_supprime_reste(session, loue, avant):
    """Enregistrée au même jour, ou plus tard et avancée par l'arrivée : elle revient telle quelle."""
    terminer_le_bail(session, loue, avant)
    attendu = _attendu(session, loue)
    supprimer_bail(attendu.id, loue.cs, session)
    session.refresh(loue.bail)
    assert (loue.bail.statut, loue.bail.date_sortie_reelle) == (StatutBail.en_cours_sortie, avant)


def test_la_sortie_corrigee_depuis_l_arrivee_reste(session, loue):
    """Le bailleur l'a avancée ensuite : c'est sa décision, plus celle de l'arrivée."""
    attendu = _attendu(session, loue)
    plus_tot = DEPART - timedelta(days=5)
    terminer_le_bail(session, loue, plus_tot)
    supprimer_bail(attendu.id, loue.cs, session)
    session.refresh(loue.bail)
    assert loue.bail.date_sortie_reelle == plus_tot
