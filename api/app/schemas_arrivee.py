"""L'arrivée ou l'achat déclaré par la personne : ce qui se saisit, ce qui se lit (#4130).

Tout est facultatif. Ces réponses ne sont pas dans `UserRead`, que lisent d'autres que le conseil :
seuls la personne, le conseil syndical et l'administrateur les reçoivent, par ces schémas.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Optional

from pydantic import BaseModel, BeforeValidator, Field

from app.models.arrivees import NatureBien
from app.schemas_communs import CorpsRecu, TexteCourt


def _ou_rien(v):
    """Un champ laissé vide n'a pas été répondu."""
    return (v.strip() or None) if isinstance(v, str) else v


#  La borne porte sur le texte, sous l'Optional : posée au-dessus, un `null` explicite lève.
_Nom = Annotated[Optional[Annotated[str, Field(max_length=120)]], BeforeValidator(_ou_rien)]
_Numero = Annotated[Optional[Annotated[str, Field(max_length=20)]], BeforeValidator(_ou_rien)]


class BienSaisi(CorpsRecu):
    nature: NatureBien
    numero: _Numero = None


class ArriveeSaisie(CorpsRecu):
    emmenage: Optional[bool] = None
    achat: Optional[bool] = None
    date_arrivee: Annotated[Optional[date], BeforeValidator(_ou_rien)] = None
    ancien_coproprietaire: _Nom = None
    achat_a_plusieurs: Optional[bool] = None
    nom_interphone: _Nom = None
    biens: list[BienSaisi] = Field(default_factory=list, max_length=10)
    #: La société propriétaire, gardée au compte. Absente : elle ne change pas ; vide : elle s'efface.
    societe: Optional[TexteCourt] = None


class LotSuggere(BaseModel):
    id: int
    nom_du_lot: str


class BienLu(BaseModel):
    id: int
    nature: str
    numero: Optional[str] = None
    traite: bool


class BienATraiter(BienLu):
    #: Les lots que cette nature et ce numéro désignent. Vide sans numéro.
    lots: list[LotSuggere] = []


class ArriveeLue(BaseModel):
    """Ce que la personne lit de ses propres réponses."""

    #: Faux : rien n'a été répondu.
    renseignee: bool = False
    traitee: bool = False
    emmenage: Optional[bool] = None
    achat: Optional[bool] = None
    date_arrivee: Optional[date] = None
    ancien_coproprietaire: Optional[str] = None
    #: Un lot est déjà rattaché au compte : le nom de l'ancien copropriétaire ne se garde plus.
    ancien_inutile: bool = False
    achat_a_plusieurs: Optional[bool] = None
    nom_interphone: Optional[str] = None
    #: La démarche d'arrivée est envoyée : le nom est dans son dossier, un autre ne partirait pas.
    interphone_inutile: bool = False
    societe: Optional[str] = None
    biens: list[BienLu] = []


class LigneProposee(BaseModel):
    """Une ligne du fichier des lots, au nom de la société déclarée ou au seul nom de famille :
    proposée au conseil, jamais appliquée."""

    import_id: int
    nom_du_fichier: str
    nom_du_lot: str


class PorteurDuNom(BaseModel):
    """Une autre personne du même nom de famille, et ses lots : de quoi arbitrer."""

    nom_affiche: str
    lots: list[str]
    #: Elle porte aussi le même prénom.
    identique: bool


class LotsDuNom(BaseModel):
    """Les lots que le nom ne suffit pas à attribuer, et qui d'autre le porte."""

    lignes: list[LigneProposee]
    porteurs: list[PorteurDuNom]


class ArriveeDuConseil(ArriveeLue):
    #: L'empreinte de ces réponses, à renvoyer en les complétant. Vide : aucune.
    version: str = ""
    biens: list[BienATraiter] = []
    lignes_de_la_societe: list[LigneProposee] = []
