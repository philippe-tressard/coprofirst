"""Ce que l'écran « Enregistrer une vente » envoie et reçoit (#4129).

Le récapitulatif est calculé par le serveur, phrases comprises : l'écran le montre, et renvoie
son `empreinte` avec l'enregistrement. Si le lot a changé entre les deux, rien n'est écrit.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas_communs import CorpsRecu


class AcheteurSaisi(CorpsRecu):
    """Un compte choisi, ou un nom. Une société n'a pas de prénom."""

    compte_id: Optional[int] = None
    nom: Optional[str] = Field(default=None, max_length=120)
    prenom: Optional[str] = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _un_nom_ou_un_compte(self):
        self.nom = (self.nom or "").strip() or None
        self.prenom = (self.prenom or "").strip() or None
        if self.compte_id is None and not self.nom:
            raise ValueError("Renseignez le nom de l'acheteur, ou choisissez son compte")
        if self.compte_id is not None:
            self.nom = self.prenom = None
        return self


class Devenir(str, Enum):
    """Ce que devient un vendeur."""

    parti = "parti"
    locataire = "locataire"  # il reste dans le lot, loué par l'acheteur
    garde = "garde"  # son compte ne change pas pour l'instant


class DevenirVendeur(CorpsRecu):
    compte_id: int
    devenir: Devenir


class ReponseBadge(CorpsRecu):
    """Un badge que le vendeur a en main et qui n'est pas celui des lots vendus."""

    type_acces: Literal["vigik", "telecommande"]
    objet_id: int
    rendu: bool


class ReponseAcces(CorpsRecu):
    """Pour qui gère ou aide ce compte sur le lot ? Pour le vendeur : son accès prend fin."""

    lien_id: int
    fin: bool


class VenteSaisie(CorpsRecu):
    lot_ids: list[int] = Field(min_length=1, max_length=50)
    date_vente: date
    #: Vide : le lot n'a pas de copropriétaire inscrit.
    vendeur_ids: list[int] = Field(default=[], max_length=20)
    acheteurs: list[AcheteurSaisi] = Field(min_length=1, max_length=20)
    #: Le rang, dans `acheteurs`, de celui qui reprend les baux. Un seul acheteur : c'est lui.
    bailleur: Optional[int] = Field(default=None, ge=0)
    devenirs: list[DevenirVendeur] = Field(default=[], max_length=20)
    badges: list[ReponseBadge] = Field(default=[], max_length=100)
    acces: list[ReponseAcces] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def _le_bailleur_est_un_acheteur(self):
        if self.bailleur is not None and self.bailleur >= len(self.acheteurs):
            raise ValueError("Le bailleur désigné n'est pas un des acheteurs")
        return self


class VenteEnregistrement(VenteSaisie):
    empreinte: str = Field(max_length=64)


class Coproprietaire(BaseModel):
    compte_id: int
    nom: str
    #: Un aidant ou un gestionnaire : son lien est peut-être la copie de celui d'un autre. Il ne
    #: vend que si le conseil le coche.
    pour_autrui: bool = False


class LotAVendre(BaseModel):
    """Un lot que la même vente peut emporter : ceux des copropriétaires de ce lot."""

    id: int
    nom_du_lot: str
    coproprietaires: list[Coproprietaire] = []


class VendeurApercu(BaseModel):
    compte_id: int
    nom: str
    #: Les lots qu'il garde.
    autres_lots: list[str] = []
    #: Il n'a plus aucun lot : son compte change, sauf si le conseil décide de le garder.
    sans_lot: bool
    devenir: Devenir


class BadgeAilleurs(BaseModel):
    """À lui, mais pas d'un lot vendu : le conseil dit s'il l'a rendu."""

    type_acces: Literal["vigik", "telecommande"]
    objet_id: int
    libelle: str
    vendeur: str
    rendu: Optional[bool] = None


class AccesADire(BaseModel):
    """Le site ne sait pas pour qui ce compte gère ou aide : le conseil le dit."""

    lien_id: int
    nom: str
    lot: str
    fin: Optional[bool] = None


class ApercuVente(BaseModel):
    """Ce que la vente va faire. `pret` : tout est répondu et rien ne l'empêche."""

    blocages: list[str] = []
    avertissements: list[str] = []
    vendeurs: list[VendeurApercu] = []
    #: Plusieurs acheteurs et un bail en cours : qui en est le bailleur ?
    demander_bailleur: bool = False
    badges_ailleurs: list[BadgeAilleurs] = []
    acces_a_dire: list[AccesADire] = []
    changements: list[str] = []
    inchange: list[str] = []
    #: Les badges à récupérer auprès du vendeur.
    a_reprendre: list[str] = []
    prevenus: list[str] = []
    pret: bool
    empreinte: str


class AcheteurSansCompte(BaseModel):
    """Noté par son nom : le conseil peut dire quel compte est le sien, ou corriger ce nom.
    `nom` s'affiche ; les deux autres sont tels que saisis."""

    id: int
    nom: str
    nom_note: str
    prenom_note: Optional[str] = None


class TexteARemettre(BaseModel):
    """L'information due à un acheteur que le site ne peut pas joindre, dans les deux langues."""

    fr: str
    en: str


class VenteFiche(BaseModel):
    """Une vente sur la fiche d'un lot."""

    id: int
    date_vente: date
    lots: list[str] = []
    #: Vides au bout de deux ans.
    vendeurs: list[str] = []
    acheteurs: list[str] = []
    a_reprendre: list[str] = []
    annulable: bool = False
    #: Pourquoi elle ne s'annule pas.
    motif: Optional[str] = None
    sans_compte: list[AcheteurSansCompte] = []
    #: Vide avec `sans_compte` rempli : l'adresse où exercer ses droits n'est pas renseignée.
    a_remettre: Optional[TexteARemettre] = None
