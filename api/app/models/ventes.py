"""La vente d'un lot, enregistrée par le conseil syndical (#4129)."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


def _cible(cle: str):
    return Field(default=None, foreign_key=cle, index=True, ondelete="SET NULL")


class RoleVente(str, Enum):
    vendeur = "vendeur"
    acheteur = "acheteur"


class Vente(SQLModel, table=True):
    """Une vente : un ou plusieurs lots, le même jour, entre les mêmes personnes.

    Elle ne donne aucun droit : ce sont les liens du lot (`UserLot`) qui en donnent. Au bout
    de deux ans il n'en reste que la date et les lots (`utils/purge_ventes`).
    """

    __tablename__ = "vente"

    id: Optional[int] = Field(default=None, primary_key=True)
    date_vente: date
    enregistree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    enregistree_par_id: Optional[int] = Field(
        default=None, foreign_key="utilisateur.id", index=True
    )
    #: Le plus grand numéro de lien (`user_lot`) quand elle s'est enregistrée : un lien plus récent
    #: est celui de quelqu'un d'entré depuis (`ventes.lu_depuis`). Vidé au bout de deux ans.
    dernier_lien: Optional[int] = None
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
    #: L'acheteur que le conseil a désigné comme bailleur des baux en cours : il les reprend, à
    #: l'enregistrement ou à son inscription.
    bailleur: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})


class NatureEffet(str, Enum):
    lien_vendeur = "lien_vendeur"
    lien_acheteur = "lien_acheteur"
    bail = "bail"
    objet = "objet"
    badge = "badge"
    mandat = "mandat"
    delegation = "delegation"
    commande = "commande"
    compte = "compte"


class VenteEffet(SQLModel, table=True):
    """Une chose que la vente a changée, et ce qu'elle était AVANT : c'est ce qui permet de
    l'annuler (`utils/vente_annulation`).

    Une cible supprimée depuis se vide (`SET NULL`) : la vente ne s'annule alors plus, sauf si
    c'est une demande de badge effacée (#4404) — il n'y a plus rien à rouvrir. Tout s'efface avec
    les parties, au bout de deux ans, `note` comprise.
    """

    __tablename__ = "vente_effet"

    id: Optional[int] = Field(default=None, primary_key=True)
    vente_id: int = Field(foreign_key="vente.id", index=True)
    #: La valeur de `NatureEffet` : elle dit laquelle des cibles est remplie.
    nature: str = Field(max_length=20)
    lien_id: Optional[int] = _cible("user_lot.id")
    bail_id: Optional[int] = _cible("location_bail.id")
    objet_id: Optional[int] = _cible("remise_objet.id")
    vigik_id: Optional[int] = _cible("vigik.id")
    telecommande_id: Optional[int] = _cible("telecommande.id")
    mandat_id: Optional[int] = _cible("mandat.id")
    delegation_id: Optional[int] = _cible("delegation.id")
    commande_id: Optional[int] = _cible("commande_acces.id")
    #: Le compte touché ; pour un bail ou un badge, celui qui l'avait avant (vide : personne).
    #: Son compte supprimé, le lien au lot l'est aussi : l'annulation s'arrête sur lui.
    compte_id: Optional[int] = _cible("utilisateur.id")
    #: Le type du lien (vide : la vente l'a créé), le statut du compte, ou `ventes.CONFIE`.
    avant: Optional[str] = Field(default=None, max_length=40)
    apres: Optional[str] = Field(default=None, max_length=40)
    #: Les rôles du compte avant la vente (`Utilisateur.roles_json`).
    roles_avant: Optional[str] = Field(default=None, max_length=200)
    #: L'échéance qu'avait le mandat.
    date_avant: Optional[date] = None
    #: Ce que le vendeur avait noté sur le bail ou l'objet. Personne ne la lit : l'acheteur n'a
    #: pas à la connaître, et le vendeur la retrouve si la vente est annulée.
    note: Optional[str] = None
