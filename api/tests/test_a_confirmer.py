"""« À confirmer » : sa date de fin, sa lecture, et ce que les apps installées en voient (#4298)."""

from datetime import timedelta

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlmodel import Session, select

from app.database import engine

from app.models.core import TicketEvolution
from app.models.tickets import STATUTS_ETUDE_OUVERTE, Ticket
from app.routers.tickets.evolutions import add_evolution, update_evolution
from app.routers.tickets.referentiels import referentiels_pour
from app.schemas import TicketEvolutionCreate, TicketEvolutionUpdate
from app.utils import horloge
from app.utils.affaires_liees import ajouter_liens
from app.utils.cloture_a_confirmer import dater_l_etat
from app.utils.fusion_affaires import fusionner
from app.utils.kanban_tickets import colonne_du_ticket
from app.utils.lecture_pastille.objets import destinataires_par_etat
from app.utils.visibility import destinataires_par_defaut, trace_lecture_par_defaut
from tests.aides_fil import cs, nettoyer_affaires  # noqa: F401
from tests.aides_hasard import marque_unique
from tests.aides_horloge import il_y_a_jours

#  Des anciennetés comptées en jours : rejouées à l'heure hostile.
pytestmark = pytest.mark.usefixtures("heure_hostile")

#: Ce que les apps publiées (iOS 1.5, Android 0.8.400) savent ENVOYER : un état de plus
#: servi `proposable` s'offrirait chez elles et son enregistrement échouerait.
CONNUS_DES_APPS_INSTALLEES = {"ouvert", "en_ag", "en_cours", "chez_prestataire", "résolu", "annulé"}


@pytest.fixture
def statuts(cs):
    return referentiels_pour(cs).statuts


def test_aucun_etat_inconnu_des_apps_installees_n_est_proposable(statuts):
    assert {s.code for s in statuts if s.proposable} == CONNUS_DES_APPS_INSTALLEES
    assert {s.code for s in statuts if s.a_proposer} == CONNUS_DES_APPS_INSTALLEES | {"a_confirmer"}


def test_le_premier_etat_servi_de_chaque_colonne_est_proposable(statuts):
    """L'iPhone 1.5 y glisse une carte sans regarder `proposable`."""
    premiers: dict[str, bool] = {}
    for s in statuts:
        if s.colonne_kanban:
            premiers.setdefault(s.colonne_kanban, s.proposable)
    assert premiers and all(premiers.values()), premiers
    assert colonne_du_ticket("a_confirmer") == "cs"


def test_la_lecture_ouverte_d_une_etude_ne_se_referme_pas():
    assert {"chez_prestataire", "a_confirmer", "résolu"} <= STATUTS_ETUDE_OUVERTE


def _dossier(statut: str) -> Ticket:
    il_y_a = il_y_a_jours(40)
    return Ticket(
        statut=statut,
        cree_le=il_y_a,
        a_confirmer_le=il_y_a + timedelta(days=10),
        ferme_le=horloge.maintenant(),
    )


def test_la_fin_est_la_mise_a_confirmer_sauf_autre_jour():
    ticket = _dossier("résolu")
    assert dater_l_etat(ticket, "a_confirmer", horloge.maintenant()).startswith("Date de fin : ")
    assert ticket.ferme_le == ticket.a_confirmer_le
    for jour in (horloge.aujourd_hui(), horloge.aujourd_hui() - timedelta(days=3)):
        dater_l_etat(ticket, "a_confirmer", horloge.maintenant(), jour)
        assert horloge.jour_civil(ticket.ferme_le) == jour
        assert ticket.cree_le <= ticket.ferme_le <= horloge.maintenant()


@pytest.mark.parametrize("ecart", [1, -60])
def test_une_date_future_ou_avant_l_ouverture_est_refusee(ecart):
    with pytest.raises(HTTPException) as refus:
        dater_l_etat(
            _dossier("résolu"),
            "a_confirmer",
            horloge.maintenant(),
            horloge.aujourd_hui() + timedelta(days=ecart),
        )
    assert refus.value.status_code == 422


def test_hors_d_a_confirmer_la_date_ne_se_choisit_pas():
    ticket = _dossier("résolu")
    fin = ticket.ferme_le
    assert dater_l_etat(ticket, "en_cours", horloge.maintenant()) is None
    assert ticket.ferme_le == fin
    with pytest.raises(HTTPException):
        dater_l_etat(ticket, "en_cours", horloge.maintenant(), horloge.aujourd_hui())


def test_la_mise_a_confirmer_est_datee():
    ticket = _dossier("a_confirmer")
    instant = horloge.maintenant()
    dater_l_etat(ticket, "en_cours", instant)
    assert ticket.a_confirmer_le == instant


@pytest.mark.parametrize("depart", ["ouvert", "en_cours"])
def test_une_etude_mise_a_confirmer_s_ouvre_et_la_suite_le_dit(depart):
    """Les deux départs fermés. L'écran présélectionne ces lecteurs, l'Historique le trace."""
    etude = Ticket(categorie="etude_travaux", statut=depart)
    avant = destinataires_par_defaut(etude)
    servis = destinataires_par_etat(etude)
    assert servis["a_confirmer"] == servis["chez_prestataire"] != avant
    etude.statut = "a_confirmer"
    assert trace_lecture_par_defaut(etude, avant)
    #  Le choix du conseil sur les lecteurs prime : l'état n'ouvre alors rien.
    etude.public_cible = '["conseil_syndical"]'
    assert trace_lecture_par_defaut(etude, avant) == []


@pytest.fixture
def close_depuis_a_confirmer(cs):
    """Un dossier à confirmer depuis 10 jours, clos par une Suite : `(session, id, suite)`."""
    with Session(engine) as session:
        t = Ticket(
            numero=f"TK-A{marque_unique(6)}",
            titre="Porte du hall",
            description="<p>Vue ?</p>",
            categorie="panne",
            statut="a_confirmer",
            auteur_id=cs.id,
            cree_le=il_y_a_jours(40),
            a_confirmer_le=il_y_a_jours(10),
        )
        session.add(t)
        session.commit()
        corps = TicketEvolutionCreate(type="etat", nouveau_statut="résolu", notifier=False)
        add_evolution(t.id, corps, BackgroundTasks(), session=session, user=cs)
        suite = session.exec(select(TicketEvolution).where(TicketEvolution.ticket_id == t.id)).one()
        yield session, t.id, suite.id
        nettoyer_affaires(session, t.id)


def _corriger(montage, cs, **champs) -> Ticket:
    session, tid, eid = montage
    update_evolution(tid, eid, TicketEvolutionUpdate(**champs), session=session, user=cs)
    session.expire_all()
    return session.get(Ticket, tid)


def test_corriger_resolu_en_annule_garde_la_date_de_fin(cs, close_depuis_a_confirmer):
    ticket = _corriger(close_depuis_a_confirmer, cs, type="etat", nouveau_statut="annulé")
    assert ticket.statut == "annulé"
    assert ticket.ferme_le == ticket.a_confirmer_le


def test_ramener_la_suite_a_un_commentaire_garde_la_mise_a_confirmer(cs, close_depuis_a_confirmer):
    session, tid, _ = close_depuis_a_confirmer
    depuis = session.get(Ticket, tid).a_confirmer_le
    ticket = _corriger(close_depuis_a_confirmer, cs, type="commentaire")
    assert ticket.statut == "a_confirmer"
    assert ticket.a_confirmer_le == depuis


def test_une_absorbee_n_est_jamais_close_avant_son_ouverture(cs, close_depuis_a_confirmer):
    session, tid, _ = close_depuis_a_confirmer
    principale = session.get(Ticket, tid)
    recente = Ticket(
        numero=f"TK-A{marque_unique(6)}",
        titre="Porte encore",
        description="<p>Idem.</p>",
        categorie="panne",
        auteur_id=cs.id,
        cree_le=il_y_a_jours(2),
    )
    session.add(recente)
    session.commit()
    rid = recente.id
    try:
        ajouter_liens(session, principale, [rid], cs)
        fusionner(session, principale, [rid], cs, None)
        session.commit()
        session.refresh(recente)
        assert recente.statut == "résolu"
        assert recente.ferme_le == recente.cree_le > principale.ferme_le
    finally:
        nettoyer_affaires(session, rid)
