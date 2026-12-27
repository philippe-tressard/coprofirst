"""Le compte d'une personne qui n'a plus de lien avec la copropriété (#4132)."""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class DepartCompte(SQLModel, table=True):
    """Où en est la fermeture d'un compte après un départ ENREGISTRÉ — jamais la cause d'un droit.

    La ligne n'existe que tant que rien ne rattache la personne : un départ corrigé, une vente
    annulée ou un retour l'efface, motif compris (`utils/depart_compte`).
    """

    __tablename__ = "depart_compte"

    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(
        foreign_key="utilisateur.id", unique=True, index=True, ondelete="CASCADE"
    )
    depart_le: date
    #: Le message est PARTI. Vide : aucune fermeture d'office.
    prevenu_le: Optional[NaiveDatetime] = None
    #: Le dernier essai manqué ; le conseil en est averti au premier.
    echec_envoi_le: Optional[NaiveDatetime] = None
    #: Le conseil le garde ouvert ; `motif` dit pourquoi, et s'efface avec cette décision.
    garde_le: Optional[NaiveDatetime] = None
    ferme_le: Optional[NaiveDatetime] = None
    #: Celui d'une décision du conseil : garder ouvert, ou fermer avant l'heure.
    motif: Optional[str] = Field(default=None, max_length=500)
    decide_par_id: Optional[int] = Field(
        default=None, foreign_key="utilisateur.id", index=True, ondelete="SET NULL"
    )


__all__ = ["DepartCompte"]
