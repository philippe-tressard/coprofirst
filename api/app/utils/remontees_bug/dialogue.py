"""Le DIALOGUE d'un bug remonté avec son auteur, dans son dossier (spec §4, #3732).

La production est le seul RELAIS entre le dossier et le ticket privé : elle seule détient
la clé de l'App, et l'agent qui trie les tickets (lot 4) n'a aucun secret de production.

## Les règles

1. **Ticket → dossier : un contrat FERMÉ** (`contrat.lire_entrant`). Seul un commentaire
   marqué, d'un auteur de confiance, atteint le dossier ; l'analyse du robot et les
   « OK » / « STOP » de l'éditeur n'en sortent jamais. Le texte libre d'une question entre
   échappé, en texte brut ; les autres messages sont des phrases du code, dans la langue
   de l'auteur (`formuler`, section `notifications`).
2. **Dossier → ticket : le moins possible.** Seuls les écrits PUBLICS de l'auteur du
   dossier, et seulement pendant qu'une question est ouverte — ni une note interne, ni le
   gestionnaire du site, ni un nom, ni une pièce jointe. Ils partent en bloc, comme la
   description (`contrat.corps_de_reponse`).
3. **La relance et la clôture vivent ici** : la production seule sait quand la question
   est arrivée et si l'auteur a répondu. Relance à `RELANCE`, clôture « faute de réponse »
   à `CLOTURE` : le ticket se ferme, le dossier le dit. Le statut du DOSSIER ne change pas :
   il appartient au gestionnaire du site.
4. **Idempotent** : chaque commentaire et chaque Suite relayés laissent une ligne
   `RemonteeMessage` (unicité en base) ; un passage rejoué ne prévient pas deux fois.
5. **Le suivi s'arrête** à la clôture, quand le ticket a disparu (404, 410), et quand la
   purge du dépôt privé l'a emporté (`CONSERVATION_JOURS`).

Les messages de l'éditeur sont des Suites `commentaire` sans compte, signées « Assistance
CoproFirst » (`noms.QUALITE_ASSISTANCE`) — comme la Suite du syndic sans compte (#2554) :
aucun type d'évolution neuf, que les apps publiées ne connaîtraient pas.

🔒 `tests/test_remontees_bug_dialogue.py`. Aucun journal ne porte un texte : des numéros.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Callable, Optional

from sqlmodel import Session, col, select

from app.models.core import MessageTicket, Ticket, TicketEvolution, Utilisateur
from app.models.tickets import StatutTicket
from app.models.remontees import RemonteeBug, RemonteeMessage
from app.utils.remontees_bug import captures, contrat, github, sortants, transport
from app.utils.valeurs import valeur

logger = logging.getLogger("hostachy.remontees_bug")

ENTRANT, SORTANT = "entrant", "sortant"
#: Le sens d'un message : écrit AU dossier (du robot, ou du site lui-même), ou relayé AU ticket.
SENS = (ENTRANT, SORTANT)
PRISE_EN_CHARGE, REPONSE, RELANCE_TYPE, SANS_REPONSE = (
    "prise_en_charge",
    "reponse",
    "relance",
    "cloture_sans_reponse",
)
#: Le dossier se clôt quand l'auteur garde privé un dossier qu'on lui proposait de
#: reclasser, ou ne répond pas (`reclassement`, #3733 ; décision de Philippe du 20/12/2026).
GARDE_PRIVE, SANS_RECLASSEMENT = "garde_prive", "cloture_sans_reclassement"
#: Les messages que le site écrit de lui-même — `contrat.TYPES_ENTRANTS` sont ceux du robot.
TYPES_DU_SITE = (
    PRISE_EN_CHARGE,
    REPONSE,
    RELANCE_TYPE,
    SANS_REPONSE,
    GARDE_PRIVE,
    SANS_RECLASSEMENT,
)

#: Une question sans réponse est rappelée, puis le dossier est clos faute de réponse.
RELANCE = timedelta(days=7)
CLOTURE = timedelta(days=21)
#: Les commentaires relus à chaque passage : une panne plus longue en perd — le robot
#: les voit restés sans écho et les réécrit.
FENETRE = timedelta(days=3)
#: Les Suites de l'auteur qui répondent : un message public (son miroir) ou une Suite.
TYPES_DE_REPONSE = ("commentaire", "reponse")

_PRISE = (
    "Votre dossier a été transmis à l'éditeur de CoproFirst, qui va l'examiner. Il pourra "
    "vous poser une question ici\xa0; votre réponse, écrite dans ce dossier, lui sera "
    "transmise, sans votre nom."
)
_QUESTION = "L'éditeur a besoin d'une précision\xa0:"
_REPONDRE = "Répondez dans ce dossier\xa0: votre réponse lui sera transmise, sans votre nom."
_CORRECTION = "Le problème est corrigé dans la version {version} de CoproFirst."
_CLOTURE = "L'éditeur a terminé l'examen de ce dossier. Merci de l'avoir signalé."
_RELANCE = (
    "Rappel\xa0: une précision vous a été demandée plus haut. Sans réponse sous {jours}\xa0"
    "jours, l'examen de ce dossier s'arrêtera."
)
_SANS_REPONSE = (
    "Faute de réponse, l'éditeur a arrêté l'examen de ce dossier. Si le problème revient, "
    "ouvrez un nouveau dossier."
)
_RECLASSEMENT = (
    "Ce dossier ne semble pas concerner le site, mais la copropriété\xa0: il relève de la "
    "catégorie «\xa0{categorie}\xa0». Avec le bouton «\xa0Reclasser\xa0» de ce dossier, il "
    "sera lu comme les autres dossiers de cette catégorie. Sinon, il sera clos."
)
_GARDE_PRIVE = (
    "Ce dossier reste privé et il est clos. Pour une demande à la copropriété, ouvrez un "
    "nouveau dossier de catégorie «\xa0{categorie}\xa0»."
)
_SANS_RECLASSEMENT = (
    "Faute de réponse, ce dossier reste privé et il est clos. Pour une demande à la "
    "copropriété, ouvrez un nouveau dossier de catégorie «\xa0{categorie}\xa0»."
)


def _phrase(gabarit: str, langue: str, **valeurs: str) -> str:
    from app.utils.messages_api import formuler

    return formuler(gabarit, langue, "notifications", **valeurs)


def rediger(
    type_: str, langue: str, *, texte: str = "", version: str = "", categorie: str = ""
) -> str:
    """PURE. Le message au dossier, en HTML : phrases du code, texte libre échappé."""
    from html import escape

    from app.utils.categories_ticket import libelle_categorie
    from app.utils.fusion_en_cours_ia import en_paragraphes

    if type_ == contrat.QUESTION:
        return (
            f"<p>{_phrase(_QUESTION, langue)}</p>"
            + en_paragraphes(texte)
            + f"<p>{_phrase(_REPONDRE, langue)}</p>"
        )
    if type_ == contrat.INFORMATION:
        return en_paragraphes(texte)
    gabarits = {
        PRISE_EN_CHARGE: (_PRISE, {}),
        contrat.CORRECTION: (_CORRECTION, {"version": version}),
        contrat.CLOTURE: (_CLOTURE, {}),
        RELANCE_TYPE: (_RELANCE, {"jours": str((CLOTURE - RELANCE).days)}),
        SANS_REPONSE: (_SANS_REPONSE, {}),
    }
    if categorie:
        nom = {"categorie": escape(libelle_categorie(categorie, langue), quote=False)}
        gabarits |= {
            contrat.RECLASSEMENT: (_RECLASSEMENT, nom),
            GARDE_PRIVE: (_GARDE_PRIVE, nom),
            SANS_RECLASSEMENT: (_SANS_RECLASSEMENT, nom),
        }
    gabarit, valeurs = gabarits[type_]
    return f"<p>{_phrase(gabarit, langue, **valeurs)}</p>"


def dossier_de(session: Session, ligne: RemonteeBug) -> Optional[Ticket]:
    """Le dossier où écrire : le sien, ou celui qui l'a absorbé à la clôture (#1704)."""
    ticket = session.get(Ticket, ligne.ticket_id)
    if ticket is not None and ticket.fusionnee_dans_id:
        ticket = session.get(Ticket, ticket.fusionnee_dans_id) or ticket
    return ticket


def ecrire(
    session: Session,
    ligne: RemonteeBug,
    type_: str,
    maintenant: datetime,
    *,
    entrant: Optional[contrat.Entrant] = None,
    commentaire_id: Optional[int] = None,
    clore: bool = False,
) -> Optional[TicketEvolution]:
    """Écrit au dossier, signé « Assistance CoproFirst », et fait sonner la cloche de
    l'auteur — SANS valider. Rend la Suite, ou `None` si le dossier n'existe plus.

    `clore` : la Suite ANNULE le dossier — une transition, avec ce qu'un changement d'état
    emporte (`suite_sections.appliquer_statut`), sans synthèse : il n'a rien à raconter.
    """
    from app.utils.cloche import sonner
    from app.utils.langue import langue_des_envois
    from app.utils.liens import lien_ticket
    from app.utils.noms import QUALITE_ASSISTANCE
    from app.utils.recuperer import ou_rien

    ticket = dossier_de(session, ligne)
    if ticket is None:
        return None
    auteur = ou_rien(session, Utilisateur, ticket.auteur_id)
    langue = langue_des_envois(auteur)
    entrant = entrant or contrat.Entrant(type=type_)
    contenu = rediger(
        type_, langue, texte=entrant.texte, version=entrant.version, categorie=entrant.categorie
    )
    suite = TicketEvolution(
        ticket_id=ticket.id,
        type="etat" if clore else "commentaire",
        ancien_statut=valeur(ticket.statut) if clore else None,
        nouveau_statut=StatutTicket.annulé.value if clore else None,
        contenu=contenu,
        auteur_id=None,
        auteur_qualite=QUALITE_ASSISTANCE,
        cree_le=maintenant,
    )
    session.add(suite)
    if clore:
        from app.routers.tickets.suite_sections import appliquer_statut

        appliquer_statut(
            session, ticket, suite, StatutTicket.annulé.value, maintenant, synthese=False
        )
    ticket.mis_a_jour_le = maintenant
    session.add(ticket)
    session.flush()
    session.add(
        RemonteeMessage(
            remontee_id=ligne.id,
            sens=ENTRANT,
            type=type_,
            commentaire_id=commentaire_id,
            evolution_id=suite.id,
            cree_le=maintenant,
        )
    )
    sonner(
        session,
        destinataire_id=ticket.auteur_id,
        type="ticket_update",
        titre=f"Message de l'Assistance CoproFirst sur le dossier {ticket.numero}",
        lien=lien_ticket(ticket.id),
    )
    return suite


def prendre_en_charge(session: Session, ligne: RemonteeBug, maintenant: datetime) -> None:
    """Le ticket vient de s'ouvrir : l'auteur l'apprend dans son dossier — SANS valider."""
    ecrire(session, ligne, PRISE_EN_CHARGE, maintenant)


# ── Le passage de la tâche ─────────────────────────────────────────────────────


def _lignes_suivies(session: Session) -> list[RemonteeBug]:
    from app.utils.remontees_bug.file import ENVOYE

    return list(
        session.exec(
            select(RemonteeBug).where(
                RemonteeBug.statut == ENVOYE,
                RemonteeBug.suivi_clos == False,  # noqa: E712 — comparaison SQL
                col(RemonteeBug.numero_ticket).is_not(None),
            )
        ).all()
    )


def _deja(session: Session, colonne, valeur: int) -> bool:
    """Ce commentaire, ou cette Suite, a-t-il déjà été relayé ?"""
    return session.exec(select(RemonteeMessage.id).where(colonne == valeur)).first() is not None


def _entrants(
    session: Session, suivies: dict[int, RemonteeBug], commentaires, maintenant: datetime
) -> int:
    ecrits = 0
    for c in commentaires:
        ligne = suivies.get(c.numero)
        entrant = contrat.lire_entrant(c.corps)
        if ligne is None or entrant is None or not contrat.de_confiance(c.association, c.auteur):
            continue
        if _deja(session, RemonteeMessage.commentaire_id, c.id):
            continue
        if entrant.type == contrat.RECLASSEMENT:
            from app.utils.remontees_bug import reclassement

            ecrits += reclassement.recevoir(session, ligne, entrant, maintenant, c.id)
        elif ecrire(session, ligne, entrant.type, maintenant, entrant=entrant, commentaire_id=c.id):
            ecrits += 1
        if entrant.type == contrat.QUESTION:
            ligne.question_posee_le, ligne.relance_le = maintenant, None
        elif entrant.type == contrat.CLOTURE:
            ligne.suivi_clos, ligne.question_posee_le = True, None
        session.add(ligne)
        session.commit()
    return ecrits


def _reponses(session: Session, ligne: RemonteeBug) -> list[TicketEvolution]:
    """Les écrits publics de l'auteur depuis la question, pas encore relayés."""
    ticket = dossier_de(session, ligne)
    if ticket is None or ticket.auteur_id is None or ligne.question_posee_le is None:
        return []
    suites = session.exec(
        select(TicketEvolution)
        .where(
            TicketEvolution.ticket_id == ticket.id,
            TicketEvolution.auteur_id == ticket.auteur_id,
            col(TicketEvolution.type).in_(TYPES_DE_REPONSE),
            col(TicketEvolution.cree_le) > ligne.question_posee_le,
        )
        .order_by(col(TicketEvolution.id))
    ).all()
    internes = set(
        session.exec(
            select(MessageTicket.evolution_id).where(
                col(MessageTicket.evolution_id).in_([s.id for s in suites]),
                MessageTicket.interne == True,  # noqa: E712 — comparaison SQL
            )
        ).all()
    )
    return [
        s
        for s in suites
        if s.id not in internes and not _deja(session, RemonteeMessage.evolution_id, s.id)
    ]


def _arreter(ligne: RemonteeBug, motif: str) -> None:
    ligne.suivi_clos, ligne.question_posee_le = True, None
    logger.info("Remontée du dossier %s : suivi arrêté (%s)", ligne.ticket_id, motif)


def _sortants(
    session: Session,
    ligne: RemonteeBug,
    maintenant: datetime,
    commenter: Callable[[int, sortants.Sortant], int],
    clore: Callable[[int], None],
) -> int:
    """Relaie les réponses de l'auteur, puis rappelle ou clôt une question restée sans."""
    from app.utils.annonce_hall import texte_brut

    relayees = 0
    try:
        for suite in _reponses(session, ligne):
            #  Ses images, décrites par l'assistant du site — jamais les fichiers (#3735).
            etat, images = captures.decrire(session, captures.images_de(suite.fichiers_urls))
            numero = commenter(
                ligne.numero_ticket,
                sortants.reponse(
                    texte_brut(suite.contenu or ""),
                    "" if etat == captures.AUCUNE else etat,
                    images,
                ),
            )
            session.add(
                RemonteeMessage(
                    remontee_id=ligne.id,
                    sens=SORTANT,
                    type=REPONSE,
                    commentaire_id=numero,
                    evolution_id=suite.id,
                    cree_le=maintenant,
                )
            )
            ligne.question_posee_le, ligne.relance_le = None, None
            relayees += 1
            session.add(ligne)
            session.commit()
        question = ligne.question_posee_le
        if question is not None and maintenant >= question + CLOTURE:
            commenter(ligne.numero_ticket, sortants.cloture_sans_reponse(CLOTURE.days))
            clore(ligne.numero_ticket)
            if ligne.reclassement_propose:
                proposee = contrat.Entrant(
                    type=SANS_RECLASSEMENT, categorie=ligne.reclassement_propose
                )
                ecrire(session, ligne, SANS_RECLASSEMENT, maintenant, entrant=proposee, clore=True)
                ligne.reclassement_propose = None
            else:
                ecrire(session, ligne, SANS_REPONSE, maintenant)
            _arreter(ligne, "sans réponse")
        elif question is not None and ligne.relance_le is None and maintenant >= question + RELANCE:
            ecrire(session, ligne, RELANCE_TYPE, maintenant)
            ligne.relance_le = maintenant
    except github.TicketDisparu:
        session.rollback()
        _arreter(ligne, "ticket disparu")
    session.add(ligne)
    session.commit()
    return relayees


def relayer(
    session: Session,
    maintenant: datetime,
    *,
    lire: Callable[[datetime], list] = transport.lire,
    commenter: Callable[[int, sortants.Sortant], int] = transport.commenter,
    clore: Callable[[int], None] = transport.clore,
) -> tuple[int, int]:
    """Un passage du relais : rend (messages écrits au dossier, réponses relayées).

    Lève `github.RemonteeImpossible` si GitHub, ou le relais d'une réplique, ne répond pas :
    l'appelant le journalise. Les gestes passent par `transport` (#3734).
    """
    from app.utils.remontees_bug.contrat import CONSERVATION_JOURS

    from app.utils.nature_affaire import est_bug
    from app.utils.remontees_bug import reclassement

    echue = maintenant - timedelta(days=CONSERVATION_JOURS)
    suivies = {}
    for ligne in _lignes_suivies(session):
        dossier = dossier_de(session, ligne)
        if ligne.envoye_le is not None and ligne.envoye_le < echue:
            _arreter(ligne, "purgé du dépôt")
        elif dossier is not None and not est_bug(dossier.categorie):
            #  Recatégorisé sur le site (correction) : il ne relève plus de l'éditeur, et
            #  le fil, désormais lu par d'autres, ne lui part plus (#3733).
            reclassement.annoncer(session, ligne, reclassement.RECLASSE_SUR_LE_SITE, maintenant)
            _arreter(ligne, "reclassé sur le site")
        else:
            suivies[ligne.numero_ticket] = ligne
        session.add(ligne)
    session.commit()
    decisions = reclassement.relayer_decisions(session, commenter, clore)
    if not suivies:
        return 0, decisions
    ecrits = _entrants(session, suivies, lire(maintenant - FENETRE), maintenant)
    relayees = sum(
        _sortants(session, ligne, maintenant, commenter, clore)
        for ligne in suivies.values()
        if not ligne.suivi_clos
    )
    return ecrits, relayees + decisions


__all__ = [
    "dossier_de",
    "prendre_en_charge",
    "relayer",
    "rediger",
    "ecrire",
    "SENS",
    "TYPES_DU_SITE",
]
