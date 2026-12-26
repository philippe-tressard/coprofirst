"""Ce qu'une personne dit de son arrivée ou de son achat, à l'inscription ou plus tard (#4130)."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class NatureBien(str, Enum):
    logement = "logement"
    cave = "cave"
    parking = "parking"


class ArriveeDeclaree(SQLModel, table=True):
    """Une déclaration, jamais un droit : seuls un bail, une vente ou un lien de lot en donnent.

    Une réponse vide n'a pas été donnée. Tout s'efface par `utils/arrivee_declaree`, au plus
    tard deux ans après `donnee_le`.
    """

    __tablename__ = "arrivee_declaree"

    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(
        foreign_key="utilisateur.id", unique=True, index=True, ondelete="CASCADE"
    )
    donnee_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    emmenage: Optional[bool] = None
    achat: Optional[bool] = None
    #: Celle de l'achat si `achat`, sinon le début du bail.
    date_arrivee: Optional[date] = None
    ancien_coproprietaire: Optional[str] = Field(default=None, max_length=120)
    achat_a_plusieurs: Optional[bool] = None
    nom_interphone: Optional[str] = Field(default=None, max_length=120)
    #: Le conseil syndical a traité tous les biens : la date, les biens et le reste sont partis.
    traitee_le: Optional[NaiveDatetime] = None


class ArriveeBien(SQLModel, table=True):
    """Un bien concerné. Le numéro, celui du lot ou de la porte, est un texte libre."""

    __tablename__ = "arrivee_bien"

    id: Optional[int] = Field(default=None, primary_key=True)
    arrivee_id: int = Field(foreign_key="arrivee_declaree.id", index=True, ondelete="CASCADE")
    #: La valeur de `NatureBien`.
    nature: str = Field(max_length=20)
    numero: Optional[str] = Field(default=None, max_length=20)
    traite_le: Optional[NaiveDatetime] = None
