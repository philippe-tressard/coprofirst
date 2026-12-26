"""La vente d'un lot, enregistrée par le conseil syndical (#4129)."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class RoleVente(str, Enum):
    vendeur = "vendeur"
    acheteur = "acheteur"


class Vente(SQLModel, table=True):
    """Une vente : un ou plusieurs lots, le même jour, entre les mêmes personnes.

    Elle ne donne aucun droit : ce sont les liens du lot (`UserLot`) qui en donnent. Au bout
    de deux ans il n'en reste que la date et les lots (`utils/ventes.purger_ventes`).
    """

    __tablename__ = "vente"

    id: Optional[int] = Field(default=None, primary_key=True)
    date_vente: date
    enregistree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    enregistree_par_id: Optional[int] = Field(
        default=None, foreign_key="utilisateur.id", index=True
    )
    #: Vide : la vente vaut. Annulée, plus rien ne la lit.
    annulee_le: Optional[NaiveDatetime] = None
    annulee_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)


class VenteLot(SQLModel, table=True):
    """Un lot de cette vente. Une place ou une cave se vend seule."""

    __tablename__ = "vente_lot"

    id: Optional[int] = Field(default=None, primary_key=True)
    vente_id: int = Field(foreign_key="vente.id", index=True)
    lot_id: int = Field(foreign_key="lot.id", index=True)


class VentePartie(SQLModel, table=True):
    """Un vendeur ou un acheteur.

    `nom` et `prenom` ne servent qu'à l'acheteur SANS compte : ils s'effacent quand son compte
    est rattaché au lot, au plus tard au bout de deux ans. Une société n'a pas de prénom.
    """

    __tablename__ = "vente_partie"

    id: Optional[int] = Field(default=None, primary_key=True)
    vente_id: int = Field(foreign_key="vente.id", index=True)
    #: La valeur de `RoleVente`.
    role: str = Field(max_length=20)
    compte_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    nom: Optional[str] = Field(default=None, max_length=120)
    prenom: Optional[str] = Field(default=None, max_length=120)
