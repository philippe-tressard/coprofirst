"""Ce qu'on saisit et ce qu'on lit du matériel et des clés (#4362).

La création ne demande que deux choses, un nom et un rangement : une fiche qui en exigerait
davantage ne serait pas remplie le jour où l'on trouve la clé.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import ClassVar, Literal, Optional

from pydantic import BaseModel, Field, computed_field, field_validator

from app.models.materiel import (
    LIBELLE_MAX,
    NOTE_MAX,
    RANGEMENT_MAX,
    REPERE_MAX,
    STOCK_MAX,
)
from app.schemas_communs import CorpsRecu, ListeJson
from app.utils.acces_personne_exterieure import PersonneExterieureBody
from app.utils.perimetres.libelles import perimetre_badge
from app.utils.perimetres.servi import LieuxServis, Rendu, libelle_complet
from app.utils.retouche_photos import PHOTOS_MAX

Nature = Literal["cle", "materiel", "consommable"]
#: Dans l'ordre où ils l'emportent : une clé introuvable n'est ni rangée ni en panne.
#: `epuise` : un consommable dont il ne reste rien.
Etat = Literal["epuise", "introuvable", "en_panne", "sorti", "disponible"]


class _Saisie(CorpsRecu):
    """Les textes d'une fiche, sans blancs autour ; un facultatif vidé ne dit rien."""

    @field_validator("libelle", "rangement", "repere", "note", mode="before", check_fields=False)
    @classmethod
    def _sans_blancs(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("repere", "note", check_fields=False)
    @classmethod
    def _vide_vaut_rien(cls, v):
        return v or None


class ObjetCree(_Saisie):
    nature: Nature
    libelle: str = Field(min_length=1, max_length=LIBELLE_MAX)
    rangement: str = Field(min_length=1, max_length=RANGEMENT_MAX)
    #: Le périmètre où il se range, pour les trois natures. Vide : non précisé.
    rangement_perimetre: list[str] = Field(default_factory=list, max_length=50)
    #: Vide : le prochain de la série (« C-04 », « M-02 », « S-03 »).
    repere: Optional[str] = Field(default=None, max_length=REPERE_MAX)
    #: Les bornes d'un stock, les plus larges ; celles de la nature : `gestes._exiger_quantite`.
    quantite: int = Field(default=1, ge=0, le=STOCK_MAX)
    #: Ce que la clé ouvre. Vide : on ne sait pas.
    perimetre_cible: list[str] = Field(default_factory=list, max_length=50)
    note: Optional[str] = Field(default=None, max_length=NOTE_MAX)
    #: Des adresses rendues par `POST /uploads/fichier`.
    photos: list[str] = Field(default_factory=list, max_length=PHOTOS_MAX)


class ObjetModifie(_Saisie):
    """Une correction partielle : ce qui n'est pas envoyé ne change pas. La nature non plus."""

    libelle: Optional[str] = Field(default=None, min_length=1, max_length=LIBELLE_MAX)
    rangement: Optional[str] = Field(default=None, min_length=1, max_length=RANGEMENT_MAX)
    rangement_perimetre: Optional[list[str]] = Field(default=None, max_length=50)
    repere: Optional[str] = Field(default=None, max_length=REPERE_MAX)
    quantite: Optional[int] = Field(default=None, ge=0, le=STOCK_MAX)
    perimetre_cible: Optional[list[str]] = Field(default=None, max_length=50)
    note: Optional[str] = Field(default=None, max_length=NOTE_MAX)
    en_panne: Optional[bool] = None


class RetoucheObjet(CorpsRecu):
    ajouter: list[str] = Field(default_factory=list, max_length=PHOTOS_MAX)
    retirer: list[str] = Field(default_factory=list, max_length=PHOTOS_MAX)


class Sortie(CorpsRecu):
    """« Je prends » : sans rien dire, un exemplaire du rangement, à revoir sous sept jours."""

    retour_prevu: Optional[date] = None
    #: La garde n'a pas de fin : aucun rappel.
    sans_retour: bool = False
    #: De main en main : l'exemplaire que quelqu'un d'autre avait, et qu'il rend ainsi.
    detention_id: Optional[int] = None


class Remise(Sortie):
    """« Confier à… » : un compte, une entreprise du carnet, OU une personne sans compte."""

    utilisateur_id: Optional[int] = None
    prestataire_id: Optional[int] = None
    personne_exterieure: Optional[PersonneExterieureBody] = None


class RetourPrevu(CorpsRecu):
    """La date attendue d'un exemplaire déjà sorti. `null` : garde permanente."""

    retour_prevu: Optional[date]


class Perte(CorpsRecu):
    """L'exemplaire que quelqu'un avait ; vide, un exemplaire qui n'est plus à sa place."""

    detention_id: Optional[int] = None


class Reapprovisionnement(CorpsRecu):
    """« Réapprovisionner » : ce qu'on ajoute au stock, jamais le nouveau total — deux membres
    du conseil qui rangent chacun une boîte s'additionnent."""

    nombre: int = Field(ge=1, le=STOCK_MAX)


class DetentionRead(BaseModel):
    id: int
    #: `compte`, `prestataire`, `exterieur`, ou `inconnu` (compte supprimé).
    genre: Literal["compte", "prestataire", "exterieur", "inconnu"]
    nom: str
    fonction: Optional[str] = None
    telephone: Optional[str] = None
    courriel: Optional[str] = None
    #: C'est le lecteur : l'écran lui dit « Je rends ».
    moi: bool = False
    pris_le: datetime
    retour_prevu: Optional[date] = None
    en_retard: bool = False
    rendu_le: Optional[datetime] = None
    perdu: bool = False
    #: Qui a enregistré la sortie, qui a enregistré la fin.
    saisi_par_nom: Optional[str] = None
    rendu_par_nom: Optional[str] = None


class ObjetRead(LieuxServis):
    LIEUX: ClassVar[dict[str, tuple[str, Rendu]]] = {
        "ouvre_libelle": ("perimetre_cible", libelle_complet),
        "rangement_lieu": ("rangement_perimetre", perimetre_badge),
    }

    id: int
    nature: Nature
    repere: str
    libelle: str
    quantite: int
    perdus: int
    #: Ce qui est à sa place : ni sorti, ni perdu. D'un consommable : ce qu'il en reste.
    disponibles: int
    etat: Etat
    #: Personne ne l'a eu sous les yeux depuis un an (`lecture.A_VERIFIER_JOURS`).
    a_verifier: bool
    perimetre_cible: ListeJson = []
    rangement: str
    rangement_perimetre: ListeJson = []
    en_panne: bool
    note: Optional[str] = None
    photos_urls: ListeJson = []
    vu_le: Optional[datetime] = None
    vu_par_nom: Optional[str] = None
    archivee: bool
    cree_le: datetime
    #: Les exemplaires dehors, le plus ancien d'abord.
    sorties: list[DetentionRead] = []
    #: Le dernier exemplaire revenu ou perdu : « la dernière personne à l'avoir eu ».
    derniere: Optional[DetentionRead] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ouvre_libelle(self) -> str:
        """« Bât. 2 › Toit » — vide quand on ne sait pas ce que la clé ouvre."""
        return self._lieu("ouvre_libelle")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def rangement_lieu(self) -> str:
        """« Bât. 2 › Caves » — vide quand le périmètre du rangement n'est pas précisé."""
        return self._lieu("rangement_lieu")


__all__ = [
    "DetentionRead",
    "Etat",
    "Nature",
    "ObjetCree",
    "ObjetModifie",
    "ObjetRead",
    "Perte",
    "Reapprovisionnement",
    "Remise",
    "RetoucheObjet",
    "RetourPrevu",
    "Sortie",
]
