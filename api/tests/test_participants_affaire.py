"""Une réponse dans la discussion d'une affaire prévient ses PARTICIPANTS (15/12/2026).

Le cas fautif : un membre du conseil ouvre une affaire pour consulter des résidents ;
l'un d'eux répond ; le conseiller lui répond — et `add_message` ne prévenait que
l'auteur de l'affaire, c'est-à-dire le conseiller lui-même. Le résident n'apprenait
jamais qu'on lui avait répondu.

Ces tests JOUENT la route (`POST /tickets/{id}/messages`) et lisent ce qui part : les
notifications posées en base (la cloche) et les courriels confiés aux tâches de fond.
La règle : `utils/participants_affaire`.
"""

from __future__ import annotations

from fastapi import BackgroundTasks
from sqlmodel import select

from app.models.core import Notification, RoleUtilisateur, Ticket
from app.models.masquages import MasquageAuteur
from app.routers.tickets import messages
from app.routers.tickets.messages_schemas import MessageCreate
from tests.aides_affaire import _compte, _creer, session  # noqa: F401

CS = RoleUtilisateur.conseil_syndical


def _ecrire(session, user, ticket_id, **champs) -> list[str]:
    """Le message de `user` ; rend les adresses des courriels confiés aux tâches de fond."""
    taches = BackgroundTasks()
    messages.add_message(
        ticket_id,
        MessageCreate(**{"contenu": "<p>Mon avis.</p>", **champs}),
        taches,
        session=session,
        user=user,
    )
    return [
        t.kwargs["to"] for t in taches.tasks if t.kwargs.get("code") == "ticket_nouveau_message"
    ]


def _sonnes(session, ticket_id) -> list[int]:
    """Les destinataires des cloches qui pointent sur cette affaire, dans l'ordre."""
    return [
        n.destinataire_id
        for n in session.exec(select(Notification).order_by(Notification.id)).all()
        if n.lien and f"/tickets/{ticket_id}" in n.lien
    ]


def _consultation(session):
    """Une affaire ouverte PAR le conseil, et un résident qui y a répondu."""
    conseil = _compte(session, role=CS)
    resident = _compte(session)
    affaire = _creer(session, conseil, categorie="panne")
    _ecrire(session, resident, affaire.id)
    return conseil, resident, affaire.id


def test_le_cas_fautif_le_conseil_auteur_repond_et_le_resident_est_prevenu(session):
    conseil, resident, ticket_id = _consultation(session)
    avant = len(_sonnes(session, ticket_id))

    courriels = _ecrire(session, conseil, ticket_id)

    assert _sonnes(session, ticket_id)[avant:] == [resident.id]
    assert courriels == [resident.email]


def test_qui_ecrit_n_est_jamais_prevenu_et_un_silencieux_non_plus(session):
    conseil, resident, ticket_id = _consultation(session)
    silencieux = _compte(session)
    avant = len(_sonnes(session, ticket_id))

    _ecrire(session, conseil, ticket_id)

    nouveaux = _sonnes(session, ticket_id)[avant:]
    assert conseil.id not in nouveaux and silencieux.id not in nouveaux


def test_un_resident_qui_ecrit_previent_le_conseil_comme_avant(session):
    conseil, resident, ticket_id = _consultation(session)
    #  Le message du résident, écrit par `_consultation`, a prévenu le conseil.
    assert conseil.id in _sonnes(session, ticket_id)
    assert resident.id not in _sonnes(session, ticket_id)


def test_une_note_interne_ne_previent_personne_ni_ne_fait_un_participant(session):
    conseil, resident, ticket_id = _consultation(session)
    autre_conseiller = _compte(session, role=CS)
    _ecrire(session, autre_conseiller, ticket_id, interne=True)
    avant = len(_sonnes(session, ticket_id))

    assert _ecrire(session, autre_conseiller, ticket_id, interne=True) == []
    assert _sonnes(session, ticket_id)[avant:] == []

    #  L'auteur d'une note seule n'est pas un participant : la réponse du conseil
    #  ne le prévient pas.
    _ecrire(session, conseil, ticket_id)
    assert autre_conseiller.id not in _sonnes(session, ticket_id)[avant:]


def test_qui_ne_lit_plus_l_affaire_n_est_plus_prevenu(session):
    conseil, resident, ticket_id = _consultation(session)
    ligne = session.get(Ticket, ticket_id)
    ligne.confidentiel = True  # refermée au conseil : le résident ne la lit plus
    session.add(ligne)
    session.commit()
    avant = len(_sonnes(session, ticket_id))

    assert _ecrire(session, conseil, ticket_id) == []
    assert _sonnes(session, ticket_id)[avant:] == []


def test_qui_a_masque_celui_qui_ecrit_n_en_recoit_rien(session):
    """Entre résidents : le conseil, lui, ne se masque pas (`auteurs_masques`)."""
    conseil, resident, ticket_id = _consultation(session)
    voisin = _compte(session)
    session.add(MasquageAuteur(masque_par_id=resident.id, auteur_id=voisin.id))
    session.commit()
    avant = len(_sonnes(session, ticket_id))

    assert resident.email not in _ecrire(session, voisin, ticket_id)
    nouveaux = _sonnes(session, ticket_id)[avant:]
    assert resident.id not in nouveaux and conseil.id in nouveaux


def test_un_participant_est_prevenu_du_message_d_un_autre_resident(session):
    """Les participants, quel que soit celui qui écrit — la règle arbitrée."""
    conseil, resident, ticket_id = _consultation(session)
    voisin = _compte(session)
    avant = len(_sonnes(session, ticket_id))

    _ecrire(session, voisin, ticket_id)

    assert resident.id in _sonnes(session, ticket_id)[avant:]


def test_un_fait_un_courriel_l_adresse_externe_d_un_participant_ne_double_pas(session):
    """Le « courriel externe » vers un participant est le plus disant : il part seul,
    et la cloche sonne quand même (`utils/envois_uniques`)."""
    conseil, resident, ticket_id = _consultation(session)
    avant = len(_sonnes(session, ticket_id))

    courriels = _ecrire(session, conseil, ticket_id, email_externe=resident.email.upper())

    assert courriels == []
    assert _sonnes(session, ticket_id)[avant:] == [resident.id]


def test_chacun_une_fois_meme_apres_plusieurs_messages(session):
    conseil, resident, ticket_id = _consultation(session)
    _ecrire(session, resident, ticket_id)
    _ecrire(session, resident, ticket_id)
    avant = len(_sonnes(session, ticket_id))

    courriels = _ecrire(session, conseil, ticket_id)

    assert _sonnes(session, ticket_id)[avant:] == [resident.id]
    assert courriels == [resident.email]
