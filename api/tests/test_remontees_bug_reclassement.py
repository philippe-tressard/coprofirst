"""🐛 Le reclassement d'un bug remonté en dossier de la copropriété (#3733, spec §6).

Ce que ces tests tiennent :

- **une liste fermée, jugée sur l'auteur** — seule une catégorie proposable, qu'il peut
  poser, atteint son dossier ; le libellé y entre échappé ;
- **l'auteur seul décide** — la proposition ne se sert qu'à lui, un second clic rend 404 ;
- **accepter, c'est corriger** — la catégorie change à l'Historique, qui dit qui lit
  désormais le dossier, et le conseil l'apprend ; le relais s'arrête au clic ;
- **refuser, ou se taire 21 jours, clôt le dossier** (« Annulé », signé de l'Assistance) ;
- **le ticket l'apprend au passage suivant** — fermé, puis commenté d'une phrase du code ;
  un dossier recatégorisé à la main ne relaie plus rien. Aucun appel réseau ne part.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.core import Notification, Ticket, TicketEvolution
from app.models.roles import RoleUtilisateur
from app.models.remontees import RemonteeBug, RemonteeMessage
from app.utils.noms import QUALITE_ASSISTANCE
from app.utils.remontees_bug import contrat, dialogue, file, github, reclassement
from tests.aides_base import compte
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_remontees_bug import (  # noqa: F401 — la fixture `suivi`
    MAINTENANT,
    NUMERO,
    Faux,
    commentaire,
    suites,
    suivi,
)


def _proposer(categorie="panne", id_=11):
    return commentaire(id_, f"<!-- coprofirst:reclassement -->\ncategorie: {categorie}")


@pytest.mark.parametrize(
    ("corps", "attendu"),
    [
        ("<!-- coprofirst:reclassement -->\ncategorie: panne", "panne"),
        ("<!-- coprofirst:reclassement -->\nCategorie : Nuisance", "nuisance"),
        ("<!-- coprofirst:reclassement -->\ncategorie: bug", None),
        ("<!-- coprofirst:reclassement -->\ncategorie: actualite", None),
        ("<!-- coprofirst:reclassement -->\ncategorie: n'importe", None),
        ("<!-- coprofirst:reclassement -->", None),
    ],
)
def test_la_categorie_proposee_est_une_liste_fermee(corps, attendu):
    entrant = contrat.lire_entrant(corps)
    assert (entrant.categorie if entrant else None) == attendu


def test_le_libelle_entre_echappe_dans_la_langue():
    fr = dialogue.rediger(contrat.RECLASSEMENT, "fr", categorie="etude_travaux")
    assert "Étude &amp; travaux" in fr and "& " not in fr
    en = dialogue.rediger(dialogue.GARDE_PRIVE, "en", categorie="panne")
    assert "remains private" in en


def test_la_proposition_atteint_le_dossier_une_seule_fois(session, suivi):
    ticket, auteur, ligne = suivi
    faux = Faux([_proposer()])
    for _ in range(2):
        dialogue.relayer(session, MAINTENANT, **faux.gestes())
    session.refresh(ligne)
    assert ligne.reclassement_propose == "panne"
    assert ligne.question_posee_le == MAINTENANT
    messages = [s for s in suites(session, ticket) if s.auteur_qualite == QUALITE_ASSISTANCE]
    assert len(messages) == 1 and "Panne" in messages[0].contenu
    assert reclassement.proposition(session, ticket, auteur, "fr").categorie == "panne"


def test_une_categorie_que_l_auteur_ne_pose_pas_n_est_pas_proposee(session, suivi):
    ticket, auteur, ligne = suivi
    faux = Faux([_proposer("etude_travaux")])  # réservée au conseil
    for _ in range(2):
        dialogue.relayer(session, MAINTENANT, **faux.gestes())
    session.refresh(ligne)
    assert ligne.reclassement_propose is None
    assert suites(session, ticket) == []
    vus = session.exec(select(RemonteeMessage).where(RemonteeMessage.commentaire_id == 11)).all()
    assert len(vus) == 1  # marqué vu, il ne se relit pas
    assert reclassement.proposition(session, ticket, auteur, "fr") is None


def _propose(moteur, *, auteur_id):
    """Un dossier Bug de `auteur_id`, sa remontée envoyée, la Panne proposée."""
    with Session(moteur) as s:
        ticket = Ticket(
            numero="TK-0009",
            titre="Porte du hall",
            description="<p>Elle ne ferme plus.</p>",
            categorie="bug",
            statut="ouvert",
            auteur_id=auteur_id,
        )
        s.add(ticket)
        s.commit()
        ligne = RemonteeBug(
            ticket_id=ticket.id,
            statut=file.ENVOYE,
            numero_ticket=NUMERO,
            envoye_le=MAINTENANT,
            reclassement_propose="panne",
            question_posee_le=MAINTENANT,
        )
        s.add(ligne)
        s.commit()
        return ticket.id, ligne.id


def test_la_proposition_ne_se_sert_qu_a_l_auteur(moteur):
    http, auteur_id = client_http(moteur, RoleUtilisateur.résident)
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    ticket_id, _ = _propose(moteur, auteur_id=auteur_id)
    servie = http.get(f"/tickets/{ticket_id}/reclassement")
    assert servie.status_code == 200, servie.text
    assert servie.json()["categorie"] == "panne" and servie.json()["libelle"] == "Panne"
    assert servie.json()["lecture"]["phrase"]
    assert admin.get(f"/tickets/{ticket_id}/reclassement").json() is None
    refus = admin.post(f"/tickets/{ticket_id}/reclassement", json={"accepter": True})
    assert refus.status_code == 404


def test_accepter_reclasse_le_dossier_et_arrete_le_relais(moteur):
    http, auteur_id = client_http(moteur, RoleUtilisateur.résident)
    _, conseiller = client_http(moteur, RoleUtilisateur.conseil_syndical)
    ticket_id, ligne_id = _propose(moteur, auteur_id=auteur_id)
    r = http.post(f"/tickets/{ticket_id}/reclassement", json={"accepter": True})
    assert r.status_code == 200, r.text
    assert r.json()["categorie"] == "panne"
    assert (
        http.post(f"/tickets/{ticket_id}/reclassement", json={"accepter": True}).status_code == 404
    )
    with Session(moteur) as s:
        ligne = s.get(RemonteeBug, ligne_id)
        assert ligne.suivi_clos and ligne.reclassement_propose is None
        historique = s.exec(
            select(TicketEvolution).where(TicketEvolution.ticket_id == ticket_id)
        ).all()
        assert len(historique) == 1 and historique[0].auteur_id == auteur_id
        assert "catégorie" in historique[0].contenu and "Panne" in historique[0].contenu
        assert "Lue par défaut" in historique[0].contenu
        prevenu = s.exec(
            select(Notification).where(Notification.destinataire_id == conseiller)
        ).all()
        assert prevenu, "le conseil n'a pas appris l'affaire neuve"
        faux = Faux()
        assert dialogue.relayer(s, MAINTENANT, **faux.gestes()) == (0, 1)
        assert faux.clos == [NUMERO] and "accepté" in faux.commentes[0][1]
        assert faux.lectures == 0  # plus rien à suivre
        assert dialogue.relayer(s, MAINTENANT, **faux.gestes()) == (0, 0)
        assert len(faux.commentes) == 1


def test_le_reclassement_ne_retire_personne_de_l_annonce(moteur, monkeypatch):
    """À la création, l'annonce cède aux courriels plus disants (`envois_uniques`) ; au
    reclassement il n'en part aucun autre : retirer leurs adresses n'avertirait personne."""
    from app.routers.tickets import arrivee

    recus = []
    monkeypatch.setattr(arrivee, "_notifier_cs_creation", lambda *a, **k: recus.append(k))
    http, auteur_id = client_http(moteur, RoleUtilisateur.résident)
    ticket_id, _ = _propose(moteur, auteur_id=auteur_id)
    with Session(moteur) as s:
        ticket = s.get(Ticket, ticket_id)
        ticket.destinataire_syndic = ticket.destinataire_cs = True
        s.add(ticket)
        s.commit()
    assert http.post(f"/tickets/{ticket_id}/reclassement", json={"accepter": True}).is_success
    assert [k["deja_servies"] for k in recus] == [set()]


def test_refuser_clot_le_dossier(moteur):
    http, auteur_id = client_http(moteur, RoleUtilisateur.résident)
    ticket_id, _ = _propose(moteur, auteur_id=auteur_id)
    r = http.post(f"/tickets/{ticket_id}/reclassement", json={"accepter": False})
    assert r.status_code == 200, r.text
    assert r.json()["categorie"] == "bug" and r.json()["statut"] == "annulé"
    with Session(moteur) as s:
        ticket = s.get(Ticket, ticket_id)
        assert ticket.ferme_le is not None
        (suite,) = s.exec(select(TicketEvolution).where(TicketEvolution.ticket_id == ticket_id))
        assert suite.type == "etat" and suite.nouveau_statut == "annulé"
        assert suite.auteur_qualite == QUALITE_ASSISTANCE and "Panne" in suite.contenu
        faux = Faux()
        dialogue.relayer(s, MAINTENANT, **faux.gestes())
        assert faux.clos == [NUMERO] and "privé" in faux.commentes[0][1]


def test_sans_reponse_le_dossier_se_clot(session, suivi):
    ticket, _, ligne = suivi
    dialogue.relayer(session, MAINTENANT, **Faux([_proposer()]).gestes())
    faux = Faux()
    dialogue.relayer(session, MAINTENANT + timedelta(days=21), **faux.gestes())
    session.refresh(ticket)
    session.refresh(ligne)
    assert ticket.statut == "annulé" and ligne.suivi_clos
    assert ligne.reclassement_propose is None
    assert faux.clos == [NUMERO]
    derniere = suites(session, ticket)[-1]
    assert derniere.type == "etat" and "Faute de réponse" in derniere.contenu


def test_un_dossier_recategorise_sur_le_site_ne_relaie_plus(session, suivi):
    ticket, auteur, ligne = suivi
    ticket.categorie = "panne"  # corrigé par le gestionnaire du site
    session.add(ticket)
    session.commit()
    faux = Faux([commentaire(4, "<!-- coprofirst:question -->\nSur quel écran ?")])
    assert dialogue.relayer(session, MAINTENANT, **faux.gestes()) == (0, 1)
    session.refresh(ligne)
    assert ligne.suivi_clos
    assert suites(session, ticket) == []  # rien n'est écrit au dossier lu par d'autres
    assert faux.clos == [NUMERO] and "changé de catégorie" in faux.commentes[0][1]


def test_un_ticket_disparu_oublie_la_decision(session, suivi):
    _, _, ligne = suivi
    reclassement.annoncer(session, ligne, reclassement.REFUSE, MAINTENANT)
    ligne.suivi_clos = True
    session.add(ligne)
    session.commit()

    def disparu(numero):
        raise github.TicketDisparu("410")

    faux = Faux()
    assert dialogue.relayer(session, MAINTENANT, **{**faux.gestes(), "clore": disparu}) == (0, 0)
    assert session.exec(select(RemonteeMessage)).all() == []


def test_le_dossier_d_un_autre_ne_se_reclasse_pas(session, suivi):
    ticket, _, ligne = suivi
    autre = compte(session, prefixe="voisin")
    ligne.reclassement_propose = "panne"
    session.add(ligne)
    session.commit()
    assert reclassement.en_cours(session, ticket, autre) is None
    ticket.statut = "résolu"
    session.add(ticket)
    session.commit()
    assert (
        reclassement.en_cours(session, ticket, session.get(type(autre), ticket.auteur_id)) is None
    )
