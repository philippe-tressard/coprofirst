"""Le RECLASSEMENT d'un bug remonté en dossier de la copropriété (spec §6, #3733, lot 2c).

Un dossier Bug ne se lit que du gestionnaire du site (#1191) ; un faux bug — une panne,
une nuisance — y resterait sans que le conseil le voie. L'éditeur (ou son robot, lot 4)
PROPOSE la catégorie sur le ticket (`contrat.RECLASSEMENT`) ; l'auteur seul décide, d'un
clic, dans son dossier. Le motif de #821 tient : rien ne se reclasse sans quelqu'un qui
tranche, et c'est ici l'auteur, parce que c'est la LECTURE de son dossier qui change.

## Les règles

1. **Une liste fermée, jugée sur l'auteur** : la catégorie vient d'un agent qui a lu un
   texte d'utilisateur. `contrat.CATEGORIES_PROPOSABLES` (ni Bug, ni Actualité), puis
   `categorie_permise` pour CET auteur — au relais et au clic.
2. **Accepter, c'est corriger** : la catégorie change par la porte de la correction
   (`correction._appliquer_contenu`, sa ligne d'Historique), avec la ligne qui dit qui lit
   désormais le dossier et tout son fil (`trace_lecture_par_defaut`). Les destinataires par
   défaut de la catégorie s'appliquent d'eux-mêmes (`visibility/defauts_affaire`), et le
   conseil l'apprend comme une affaire neuve (`arrivee.annoncer_au_conseil`).
3. **Refuser, ou se taire 21 jours, clôt le dossier** (décision de Philippe du
   20/12/2026) : une Suite « Annulé » de l'Assistance, qui dit où déposer la demande.
4. **Le clic n'appelle pas GitHub** : la décision s'écrit en base (`RemonteeMessage`
   sortant, sans commentaire), et le passage suivant du relais la dit au ticket et le ferme
   — des phrases du code, jamais un texte d'utilisateur. Fermer avant de commenter : un
   passage interrompu se rejoue sans doublon.
5. **Le relais s'arrête dans la même transaction** que la décision (`suivi_clos`) : le fil
   d'un dossier lu par d'autres ne part plus chez l'éditeur. Un dossier recatégorisé à la
   main sur le site s'arrête de même, au passage suivant (`dialogue.relayer`).

🔒 `tests/test_remontees_bug_reclassement.py`. Aucun journal ne porte un texte : des numéros.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Callable, Optional

from fastapi import BackgroundTasks
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.models.core import STATUTS_TICKET_CLOS, Ticket, Utilisateur
from app.models.remontees import RemonteeBug, RemonteeMessage
from app.utils.lecture_pastille.modele import Lecture
from app.utils.nature_affaire import est_bug
from app.utils.remontees_bug import contrat, dialogue, github
from app.utils.valeurs import valeur

logger = logging.getLogger("hostachy.remontees_bug")

ACCEPTE, REFUSE, RECLASSE_SUR_LE_SITE = (
    "reclassement_accepte",
    "reclassement_refuse",
    "reclasse_sur_le_site",
)
#: Ce que le relais dit au ticket, une fois la décision prise — des phrases du code.
_AU_TICKET = {
    ACCEPTE: "L'auteur a accepté le reclassement en « {categorie} » : le dossier suit son "
    "cours sur le site, il ne relève plus de l'éditeur.",
    REFUSE: "L'auteur a gardé son dossier privé : il est clos sur le site.",
    RECLASSE_SUR_LE_SITE: "Le dossier a changé de catégorie sur le site (« {categorie} ») : "
    "il ne relève plus de l'éditeur.",
}


class PropositionReclassement(BaseModel):
    """Ce que l'auteur lit avant de décider : la catégorie, et qui lira son dossier."""

    categorie: str
    libelle: str
    lecture: Lecture


def _ouvert(ticket: Ticket) -> bool:
    """Un dossier qu'on peut encore reclasser : un Bug, ni absorbé, ni clos."""
    return (
        est_bug(ticket.categorie)
        and ticket.fusionnee_dans_id is None
        and valeur(ticket.statut) not in STATUTS_TICKET_CLOS
    )


def recevoir(
    session: Session,
    ligne: RemonteeBug,
    entrant: contrat.Entrant,
    maintenant: datetime,
    commentaire_id: int,
) -> int:
    """La proposition du ticket : écrite au dossier si son auteur peut poser la catégorie.

    Rend 1 si elle l'a été. Refusée, le commentaire est marqué vu — il ne se relit pas
    à chaque passage. SANS valider.
    """
    from app.auth.gestes_affaire import categorie_permise
    from app.utils.recuperer import ou_rien

    ticket = dialogue.dossier_de(session, ligne)
    auteur = ou_rien(session, Utilisateur, ticket.auteur_id) if ticket else None
    if ticket is None or auteur is None or not _ouvert(ticket):
        recevable = False
    else:
        recevable = categorie_permise(entrant.categorie, auteur)
    if not recevable:
        logger.info("Remontée du dossier %s : reclassement non proposable", ligne.ticket_id)
        session.add(
            RemonteeMessage(
                remontee_id=ligne.id,
                sens=dialogue.ENTRANT,
                type=contrat.RECLASSEMENT,
                commentaire_id=commentaire_id,
                cree_le=maintenant,
            )
        )
        return 0
    dialogue.ecrire(
        session,
        ligne,
        contrat.RECLASSEMENT,
        maintenant,
        entrant=entrant,
        commentaire_id=commentaire_id,
    )
    ligne.reclassement_propose = entrant.categorie
    ligne.question_posee_le, ligne.relance_le = maintenant, None
    return 1


def en_cours(
    session: Session, ticket: Ticket, lecteur: Optional[Utilisateur]
) -> Optional[RemonteeBug]:
    """La remontée dont l'auteur a une proposition à trancher — ou `None`.

    Le lecteur doit être l'auteur, le dossier encore ouvert au reclassement, et la
    catégorie toujours permise à ce compte (ses rôles ont pu changer depuis).
    """
    from app.auth.gestes_affaire import categorie_permise

    if lecteur is None or lecteur.id != ticket.auteur_id or not _ouvert(ticket):
        return None
    ligne = session.exec(select(RemonteeBug).where(RemonteeBug.ticket_id == ticket.id)).first()
    if ligne is None or ligne.suivi_clos or not ligne.reclassement_propose:
        return None
    return ligne if categorie_permise(ligne.reclassement_propose, lecteur) else None


def proposition(
    session: Session, ticket: Ticket, lecteur: Optional[Utilisateur], langue: str
) -> Optional[PropositionReclassement]:
    """Servie à l'auteur seul : la catégorie, son libellé, et la pastille de qui lira."""
    from app.utils.categories_ticket import libelle_categorie
    from app.utils.lecture_pastille.objets import lecture_de_saisie

    ligne = en_cours(session, ticket, lecteur)
    if ligne is None:
        return None
    code = ligne.reclassement_propose
    lecture = lecture_de_saisie(
        categorie=code,
        statut=ticket.statut,
        confidentiel=ticket.confidentiel is True,
        public_cible=ticket.public_cible,
        perimetre_cible=ticket.perimetre_cible,
        reserve_perimetre=ticket.reserve_perimetre is True,
        langue=langue,
    )
    return PropositionReclassement(
        categorie=code, libelle=libelle_categorie(code, langue), lecture=lecture
    )


def annoncer(session: Session, ligne: RemonteeBug, type_: str, maintenant: datetime) -> None:
    """La décision, à dire au ticket au passage suivant du relais — SANS valider."""
    session.add(
        RemonteeMessage(remontee_id=ligne.id, sens=dialogue.SORTANT, type=type_, cree_le=maintenant)
    )


def _arreter(session: Session, ligne: RemonteeBug, type_: str, maintenant: datetime) -> None:
    annoncer(session, ligne, type_, maintenant)
    ligne.reclassement_propose = None
    ligne.suivi_clos, ligne.question_posee_le, ligne.relance_le = True, None, None
    session.add(ligne)


def accepter(
    session: Session,
    ticket: Ticket,
    ligne: RemonteeBug,
    auteur: Utilisateur,
    background_tasks: Optional[BackgroundTasks],
    maintenant: datetime,
) -> None:
    """L'auteur reclasse son dossier : la catégorie change comme par une correction, et le
    conseil l'apprend comme une affaire neuve. Valide."""
    from app.auth.deps import est_moderateur
    from app.routers.tickets.arrivee import annoncer_au_conseil
    from app.routers.tickets.correction import _appliquer_contenu, ligne_de_correction
    from app.schemas import TicketUpdate
    from app.utils.kanban_tickets import suivi_par_defaut
    from app.utils.visibility.defauts_affaire import destinataires_par_defaut
    from app.utils.visibility.trace_droits import trace_lecture_par_defaut

    lue_avant = destinataires_par_defaut(ticket)
    code = ligne.reclassement_propose
    changes = _appliquer_contenu(TicketUpdate(categorie=code), ticket, est_cs=False)
    ticket.suivi_kanban = suivi_par_defaut(code)
    changes += trace_lecture_par_defaut(ticket, lue_avant)
    est_cs = est_moderateur(auteur)
    ticket.mis_a_jour_le = maintenant
    session.add(ticket)
    session.add(ligne_de_correction(ticket, changes, auteur.id, est_cs=est_cs))
    _arreter(session, ligne, ACCEPTE, maintenant)
    #  Aucun autre courriel ne part au reclassement : personne n'est « déjà servi », et
    #  retirer les adresses de la création laisserait sans nouvelle ceux qu'elle visait.
    annoncer_au_conseil(
        session, ticket, auteur, background_tasks, est_cs=est_cs, deja_servies=set()
    )
    session.commit()


def refuser(session: Session, ligne: RemonteeBug, maintenant: datetime) -> None:
    """L'auteur garde son dossier privé : il se clôt, et dit où déposer la demande. Valide."""
    proposee = contrat.Entrant(type=dialogue.GARDE_PRIVE, categorie=ligne.reclassement_propose)
    dialogue.ecrire(session, ligne, dialogue.GARDE_PRIVE, maintenant, entrant=proposee, clore=True)
    _arreter(session, ligne, REFUSE, maintenant)
    session.commit()


def _au_ticket(session: Session, message: RemonteeMessage, ligne: RemonteeBug) -> str:
    dossier = dialogue.dossier_de(session, ligne)
    return _AU_TICKET[message.type].format(categorie=valeur(dossier.categorie) if dossier else "?")


def relayer_decisions(
    session: Session,
    commenter: Callable[[int, str], int],
    clore: Callable[[int], None],
) -> int:
    """Dit au ticket les décisions prises depuis le passage précédent, et le ferme.

    Aucun appel à GitHub quand il n'y en a pas. Un ticket disparu n'a plus rien à
    apprendre : la décision est oubliée. Rend le nombre de décisions relayées.
    """
    attente = session.exec(
        select(RemonteeMessage)
        .where(
            RemonteeMessage.sens == dialogue.SORTANT,
            col(RemonteeMessage.commentaire_id).is_(None),
            col(RemonteeMessage.type).in_(tuple(_AU_TICKET)),
        )
        .order_by(col(RemonteeMessage.id))
    ).all()
    relayees = 0
    for message in attente:
        ligne = session.get(RemonteeBug, message.remontee_id)
        try:
            clore(ligne.numero_ticket)
            message.commentaire_id = commenter(
                ligne.numero_ticket, _au_ticket(session, message, ligne)
            )
            session.add(message)
            relayees += 1
        except github.TicketDisparu:
            session.rollback()
            session.delete(session.get(RemonteeMessage, message.id))
            logger.info("Remontée du dossier %s : ticket disparu", ligne.ticket_id)
        session.commit()
    return relayees


__all__ = [
    "ACCEPTE",
    "REFUSE",
    "RECLASSE_SUR_LE_SITE",
    "PropositionReclassement",
    "accepter",
    "annoncer",
    "en_cours",
    "proposition",
    "recevoir",
    "refuser",
    "relayer_decisions",
]
