"""Supprimer un compte laisse ses affaires — l'auteur devient « Ancien résident » (#1688).

Le défaut, rejoué : `supprimer_compte` passe par la purge référentielle, qui
SUPPRIME toute ligne dont la référence au compte est obligatoire. L'auteur d'une
affaire, de son fil et de ses messages l'était : un résident qui avait signalé
une panne emportait l'affaire, les réponses des autres et l'entrée du carnet
d'entretien — par la suppression de l'administrateur aujourd'hui, par la purge
des comptes inactifs demain. Arbitrage du 10/10/2026 : le contenu COLLECTIF
reste, sans nom ; ce qui n'appartient qu'à la personne part avec elle.

La décision tient dans le modèle : une référence FACULTATIVE est déliée par la
purge au lieu d'emporter la ligne. Le test le vérifie par le geste réel.
"""

from __future__ import annotations

import pytest
from sqlmodel import select

from app.models.core import RoleUtilisateur, Ticket, TicketEvolution, Utilisateur
from app.models.tickets import MessageTicket
from app.routers.tickets.commun import evol_read, ticket_read
from app.utils.copie_auteur import proprietaire
from app.utils.noms import ANCIEN_RESIDENT
from app.utils.suppression_compte import supprimer_compte
from tests.aides_affaire import _compte, _corriger, _creer, _suite, session  # noqa: F401


def test_l_affaire_de_l_auteur_supprime_reste_et_son_fil_aussi(session):
    auteur = _compte(session)
    conseil = _compte(session, role=RoleUtilisateur.conseil_syndical)
    affaire = _creer(session, auteur, categorie="panne")
    _suite(session, auteur, affaire.id, contenu="<p>L'ascenseur s'arrête au 3ᵉ.</p>")
    _suite(session, conseil, affaire.id, contenu="<p>Le prestataire passe jeudi.</p>")
    session.add(MessageTicket(ticket_id=affaire.id, auteur_id=auteur.id, contenu="Merci."))
    session.add(MessageTicket(ticket_id=affaire.id, auteur_id=conseil.id, contenu="Noté."))
    session.commit()
    auteur_id, affaire_id = auteur.id, affaire.id

    supprimer_compte(session, auteur_id)
    session.commit()
    session.expire_all()

    assert session.get(Utilisateur, auteur_id) is None
    restee = session.get(Ticket, affaire_id)
    assert restee is not None, "l'affaire est partie avec le compte de son auteur"
    assert restee.auteur_id is None

    fil = session.exec(select(TicketEvolution).where(TicketEvolution.ticket_id == affaire_id)).all()
    contenus = {e.contenu: e.auteur_id for e in fil}
    assert contenus["<p>L'ascenseur s'arrête au 3ᵉ.</p>"] is None
    assert contenus["<p>Le prestataire passe jeudi.</p>"] == conseil.id

    messages = session.exec(
        select(MessageTicket).where(MessageTicket.ticket_id == affaire_id)
    ).all()
    assert {m.contenu: m.auteur_id for m in messages} == {"Merci.": None, "Noté.": conseil.id}

    #  …et l'écran le dit, sans nom ni « ? ».
    assert ticket_read(restee, session, conseil).auteur_nom == ANCIEN_RESIDENT
    anonyme = next(e for e in fil if e.auteur_id is None)
    assert evol_read(anonyme, session).auteur_nom == ANCIEN_RESIDENT


def test_le_nom_saisi_pour_un_compte_part_avec_lui(session):
    """Le dossier d'un arrivant porte son nom et son adresse en clair : il restait signé d'eux.
    Le nom d'une personne EXTÉRIEURE, sans compte, n'est pas touché (#3303)."""
    arrivant, conseil = _compte(session), _compte(session, role=RoleUtilisateur.conseil_syndical)
    ids = [_creer(session, qui, categorie="panne").id for qui in (arrivant, conseil)]
    sien, autre = (session.get(Ticket, i) for i in ids)
    for affaire, compte in ((sien, arrivant.id), (autre, None)):
        affaire.saisi_pour_user_id = compte
        affaire.saisi_pour_nom, affaire.saisi_pour_email = "Mme Exemple", "m@exemple.test"
        session.add(affaire)
    session.commit()

    supprimer_compte(session, arrivant.id)
    session.commit()
    session.expire_all()

    sien, autre = (session.get(Ticket, i) for i in ids)
    assert (sien.saisi_pour_nom, sien.saisi_pour_email) == (None, None)
    assert proprietaire(session, sien) == (None, None)
    assert (autre.saisi_pour_nom, autre.saisi_pour_email) == ("Mme Exemple", "m@exemple.test")


@pytest.mark.parametrize(
    ("saisi", "reste"),
    [
        ("Mme MORIN-LEGRAND Zoé", None),
        ("morin-legrand", None),  # le nom de famille seul
        (None, None),
        ("M. et Mme Morin-Légrand", "M. et Mme Morin-Légrand"),  # un couple, une adresse
        ("Paul Morin-Légrand", "Paul Morin-Légrand"),
    ],
)
def test_saisi_avant_son_inscription_l_adresse_part_et_le_nom_s_il_est_le_sien(
    session, saisi, reste
):
    """Un courriel transféré avant l'inscription pose nom et adresse, sans compte (#3303) :
    l'adresse est la sienne ; le nom peut être celui d'une autre personne qui la partage."""
    resident, conseil = _compte(session), _compte(session, role=RoleUtilisateur.conseil_syndical)
    resident.prenom, resident.nom = "Zoé", "Morin-Légrand"
    affaire = session.get(Ticket, _creer(session, conseil, categorie="panne").id)
    affaire.saisi_pour_nom, affaire.saisi_pour_email = saisi, f" {resident.email.upper()}"
    session.add_all([affaire, resident])
    session.commit()

    supprimer_compte(session, resident.id)
    session.commit()
    session.refresh(affaire)

    assert (affaire.saisi_pour_nom, affaire.saisi_pour_email) == (reste, None)


def test_l_affaire_anonyme_avance_encore(session):
    """Le conseil la fait avancer : « prévenir l'auteur » n'a plus personne à prévenir."""
    auteur = _compte(session)
    conseil = _compte(session, role=RoleUtilisateur.conseil_syndical)
    affaire = _creer(session, auteur, categorie="panne")
    affaire_id = affaire.id
    supprimer_compte(session, auteur.id)
    session.commit()

    _suite(session, conseil, affaire_id, type="etat", nouveau_statut="en_cours", notifier=True)
    _suite(session, conseil, affaire_id, contenu="<p>Relancé.</p>", notifier=True)
    #  Corriger le contenu reste à l'auteur ou à l'administration : sans auteur,
    #  c'est l'administration.
    admin = _compte(session, role=RoleUtilisateur.admin)
    _corriger(session, admin, affaire_id, titre="Ascenseur à l'arrêt")

    assert session.get(Ticket, affaire_id).titre == "Ascenseur à l'arrêt"


def test_un_sondage_vote_et_un_document_restent_et_le_resultat_ne_bouge_pas(session):
    """#1821 : un ancien membre du conseil n'emporte ni ses documents ni ses consultations."""
    from app.models.communaute import OptionSondage, Sondage, VoteSondage
    from app.models.documents import Document

    membre = _compte(session, role=RoleUtilisateur.conseil_syndical)
    votant = _compte(session)
    sondage = Sondage(question="Repeindre le hall ?", auteur_id=membre.id)
    session.add(sondage)
    session.commit()
    oui = OptionSondage(sondage_id=sondage.id, libelle="Oui")
    session.add(oui)
    session.commit()
    for qui in (membre, votant):
        session.add(VoteSondage(sondage_id=sondage.id, option_id=oui.id, user_id=qui.id))
    doc = Document(titre="Règlement", fichier_nom="r.pdf", publie_par_id=membre.id)
    session.add(doc)
    session.commit()
    sondage_id, doc_id = sondage.id, doc.id

    supprimer_compte(session, membre.id)
    session.commit()
    session.expire_all()

    assert session.get(Sondage, sondage_id).auteur_id is None
    votes = session.exec(select(VoteSondage).where(VoteSondage.sondage_id == sondage_id)).all()
    assert len(votes) == 2, "le résultat d'une consultation a changé avec un compte supprimé"
    assert session.get(Document, doc_id).publie_par_id is None


def test_ce_qui_n_appartient_qu_a_la_personne_part_toujours(session):
    """L'anonymisation ne garde que le contenu collectif : la purge reste une purge."""
    from app.models.core import Notification

    personne = _compte(session)
    session.add(Notification(destinataire_id=personne.id, type="info", titre="t"))
    session.commit()
    pid = personne.id

    supprimer_compte(session, pid)
    session.commit()

    assert not session.exec(select(Notification).where(Notification.destinataire_id == pid)).all()
