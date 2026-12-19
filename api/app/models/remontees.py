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
    #  L'agent de l'appareil qui a créé l'affaire (navigateur, app iOS ou Android), tronqué :
    #  la plateforme se lit là, faute d'un en-tête qui la porte.
    agent: Optional[str] = None
