"""Le suivi d'une demande de badge, et le stock du conseil (#4370, 30/12/2026).

La demande elle-même est `CommandeAcces` (`models/validations`). Ce module porte ce que son
parcours ajoute : une ligne par étape faite, et une ligne par stock compté.

Le stock n'est PAS une seconde liste de badges : un badge en stock est un badge du parc sans
lot, ni porteur, ni prestataire (`utils/demandes_acces/stock`). `StockAcces` dit seulement que
quelqu'un l'a compté : sans elle, zéro voudrait dire « on ne sait pas ».
"""

from __future__ import annotations

from typing import Optional

from pydantic import NaiveDatetime
from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from app.utils import horloge


class EtapeDemandeAcces(SQLModel, table=True):
    """Une étape faite : laquelle, quand, par qui. Rien pour une étape à faire."""

    __tablename__ = "etape_demande_acces"
    __table_args__ = (UniqueConstraint("commande_id", "etape", name="uq_etape_demande_acces"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    commande_id: int = Field(foreign_key="commande_acces.id", index=True, ondelete="CASCADE")
    #: `demandes_acces.etapes` : une étape du parcours, ou la liste envoyée au demandeur.
    etape: str = Field(max_length=20)
    fait_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: Vide : son compte est supprimé. L'écran garde la date et ne nomme personne.
    fait_par_id: Optional[int] = Field(
        default=None, foreign_key="utilisateur.id", index=True, ondelete="SET NULL"
    )


class StockAcces(SQLModel, table=True):
    """Un stock que le conseil a compté : les télécommandes, ou les Vigik d'un bâtiment.

    `batiment_id` vide : le stock vaut pour toute la copropriété.
    """

    __tablename__ = "stock_acces"
    __table_args__ = (
        UniqueConstraint(
            "type_acces", "batiment_id", name="uq_stock_acces", postgresql_nulls_not_distinct=True
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    #: La clé du type (`utils/types_acces`) : « vigik » ou « telecommande ».
    type_acces: str = Field(max_length=20)
    batiment_id: Optional[int] = Field(
        default=None, foreign_key="batiment.id", index=True, ondelete="CASCADE"
    )
    initialise_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: Le seuil est franchi et le conseil prévenu : une fois, jusqu'à ce que le stock remonte.
    alerte_le: Optional[NaiveDatetime] = None
    #: Le dernier courriel de stock parti au syndic.
    envoye_le: Optional[NaiveDatetime] = None


__all__ = ["EtapeDemandeAcces", "StockAcces"]
