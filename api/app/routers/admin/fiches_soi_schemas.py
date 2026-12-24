"""« Ma fiche » : la fiche d'une personne, telle qu'ELLE la lit (#4026).

Même dossier que celui du conseil (`fiches_schemas.FichePersonne`), assemblé par le même
module — mais chaque schéma est une liste ÉCRITE de ce qui sort. Ce qui n'y est pas ne part
pas : `MaFiche` se remplit depuis le dossier du conseil, et pydantic y laisse le reste.

## Ce qu'elle ne montre pas (arbitré le 24/12/2026)

- ce que le conseil se dit : son commentaire sur un badge, l'exception qu'il a décidée,
  l'auteur d'une modification, la section « À vérifier » ;
- les AUTRES, au-delà de leur nom : ni courriel, ni téléphone, ni identifiant qui mènerait à
  leur fiche ;
- les notes d'un bail et d'un objet remis à qui n'en est pas le bailleur (`ObjetRecuOut`,
  #3974) : le locataire ne les lit nulle part.

À la place du commentaire : `note_occupant`, ce que le conseil DIT à l'occupant.
🔒 `test_ma_fiche.py` refuse le retour de chacun, dans la réponse comme dans le PDF.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel

from app.routers.admin.fiches_schemas import CommandeFiche, CompteFiche, Participation
from app.routers.bailleur.commun import ObjetRecuOut


class PersonneNommee(BaseModel):
    """Quelqu'un d'autre : son nom, et rien de plus."""

    nom: str


class PersonneExterieureNommee(PersonneNommee):
    """Celle à qui le lot a confié un badge (#3777), sans ses coordonnées."""

    fonction: str


class LotDeMaFiche(BaseModel):
    id: int
    nom_du_lot: str
    libelle_type_complet: str
    batiment_situation: Optional[str] = None
    etage_libelle_complet: str = ""
    type_lien: Optional[str] = None
    type_lien_libelle: str = ""
    occupants: list[PersonneNommee] = []
    coproprietaires: list[PersonneNommee] = []


class BailDeMaFiche(BaseModel):
    id: int
    lot_id: int
    lot_nom: str = ""
    statut: str
    statut_libelle: str = ""
    date_entree: date
    date_entree_connue: bool = True
    date_sortie_prevue: Optional[date] = None
    date_sortie_reelle: Optional[date] = None
    bailleur: PersonneNommee
    locataire: PersonneNommee
    objets: list[ObjetRecuOut] = []
    #: Au bailleur seul — `None` pour le locataire.
    notes: Optional[str] = None


class MandatDeMaFiche(BaseModel):
    id: int
    lot_id: int
    lot_nom: str = ""
    mandataire: PersonneNommee
    bailleur: PersonneNommee
    date_debut: date
    date_fin: Optional[date] = None
    actif: bool


class DelegationDeMaFiche(BaseModel):
    id: int
    mandant_nom: str
    aidant_nom: str
    date_debut: date
    date_fin: Optional[date] = None
    statut_libelle: str = ""


class AccesDeMaFiche(BaseModel):
    id: int
    code: str
    type_acces: str
    type_libelle: str = ""
    lot_id: Optional[int] = None
    lot_libelle: Optional[str] = None
    statut: str
    statut_libelle: str = ""
    perimetre_libelle: str = ""
    porteur_nom: str
    porteurs: list[PersonneNommee] = []
    chez_locataire: bool = False
    locataire_nom: Optional[str] = None
    personne_exterieure: Optional[PersonneExterieureNommee] = None
    note_occupant: Optional[str] = None


class AffaireDeMaFiche(BaseModel):
    id: int
    numero: str
    titre: str
    etat_libelle: str = ""
    close: bool = False
    lot_nom: Optional[str] = None
    auteur: PersonneNommee
    cree_le: datetime
    ferme_le: Optional[datetime] = None


class MaFiche(BaseModel):
    """Mon dossier, dans l'ordre de ses sections — celui de la fiche du conseil."""

    compte: CompteFiche
    lots: list[LotDeMaFiche] = []
    baux: list[BailDeMaFiche] = []
    mandats: list[MandatDeMaFiche] = []
    delegations: list[DelegationDeMaFiche] = []
    acces: list[AccesDeMaFiche] = []
    affaires: list[AffaireDeMaFiche] = []
    participation: Participation = Participation()
    commandes: list[CommandeFiche] = []
    demande_profil_en_attente: bool = False
