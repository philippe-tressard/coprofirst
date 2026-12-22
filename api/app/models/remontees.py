"""La REMONTÉE d'un bug vers l'éditeur : la file d'envoi (spec `remontee-bugs.md`).

Une affaire de catégorie « Bug » ouvre un ticket dans le dépôt PRIVÉ des signalements
(`utils/remontees_bug`). La ligne se pose dans la transaction de l'affaire, puis la tâche
`remontees_bug` l'envoie et réessaie : un envoi direct perdrait le signalement si GitHub ou
le nœud tombe, et l'affaire ne doit jamais échouer à cause de GitHub.

La ligne ne porte RIEN de personnel : l'affaire est relue à l'envoi. Elle part avec
l'affaire (`routers/tickets/crud.delete_ticket`).

Aucune `Relationship` : les liens se déclarent par nom de table.
"""

from typing import Optional

import sqlalchemy as sa
from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class RemonteeBug(SQLModel, table=True):
    """Un bug à remonter, ou remonté : l'affaire, son état d'envoi, le ticket ouvert."""

    __tablename__ = "remontee_bug"
    id: Optional[int] = Field(default=None, primary_key=True)
    ticket_id: int = Field(foreign_key="ticket.id", index=True, unique=True)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #  `utils/remontees_bug/file.STATUTS` : en_attente | envoye | abandonne.
    statut: str = Field(default="en_attente", index=True)
    tentatives: int = 0
    #  Le prochain essai : un échec repousse l'envoi (`file.DELAIS`).
    prochain_essai_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #  Le motif du dernier refus, en clair et court — jamais une donnée de la requête.
    motif: Optional[str] = None
    #  Le numéro du ticket ouvert dans le dépôt privé.
    numero_ticket: Optional[int] = None
    envoye_le: Optional[NaiveDatetime] = None
    #  Le dialogue avec l'auteur (#3732, `utils/remontees_bug/dialogue`) : la question
    #  ouverte, sa relance, et la fin du suivi (clôture, ticket disparu, purge échue).
    question_posee_le: Optional[NaiveDatetime] = None
    relance_le: Optional[NaiveDatetime] = None
    suivi_clos: bool = Field(default=False, sa_column_kwargs={"server_default": sa.false()})
    #: La catégorie que l'éditeur propose à l'auteur (`contrat.RECLASSEMENT`, #3733), tant
    #: qu'il n'a pas répondu — le bouton du dossier ne s'offre que là.
    reclassement_propose: Optional[str] = None
    #: Les images du dossier décrites par l'assistant IA du site, une fois pour toutes
    #: (`remontees_bug.captures.encoder`, #3735) : un nouvel essai d'envoi ne les refacture
    #: pas. `None` : pas encore décrites.
    pieces_decrites: Optional[str] = None


class RemonteeMessage(SQLModel, table=True):
    """Un message relayé entre le ticket et le dossier — des identifiants, jamais un texte.

    L'unicité du commentaire GitHub (entrant) et de la Suite du dossier (sortant, ou écrite
    par un entrant) rend le relais IDEMPOTENT : un passage rejoué ne prévient pas deux fois.
    `evolution_id` sans clé étrangère : l'auteur peut retirer sa Suite, la trace reste.
    """

    __tablename__ = "remontee_message"
    id: Optional[int] = Field(default=None, primary_key=True)
    remontee_id: int = Field(foreign_key="remontee_bug.id", index=True)
    #  `utils/remontees_bug/dialogue.SENS` : entrant (ticket → dossier) | sortant.
    sens: str
    #  `contrat.TYPES_ENTRANTS`, ou `dialogue.TYPES_DU_SITE` (prise en charge, relance…).
    type: str
    commentaire_id: Optional[int] = Field(
        default=None, sa_type=sa.BigInteger, unique=True, index=True
    )
    evolution_id: Optional[int] = Field(default=None, unique=True, index=True)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
