"""Les schémas des gestes d'un résident sur ses accès : commande, déclaration, perte.

Sortis de `app/schemas.py` (#1566) : seul `resident.py` s'en sert.

## Les réponses typées (#2507, 04/11/2026)

L'app iOS génère son client depuis le contrat : une route sans `response_model`
y est annoncée `{}`, et l'app relisait la réponse à la main. `BadgeDeclare` et
`AccesSignalePerdu` disent ce que les routes rendaient déjà.

🔴 Un refus de la déclaration (code vide, type inconnu) était un 422 au `detail`
TEXTE, quand le contrat annonce un `HTTPValidationError` — une liste. Un client
typé ne pouvait pas le décoder. La règle vit désormais dans `DeclarerBadgeBody`,
dont les validateurs rendent la forme annoncée ; le site lit les deux
(`detail-erreur.ts`), avec le même message.
"""

from datetime import datetime
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, Field, field_validator, model_validator

from app.models.core import StatutAcces
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.annuaire_sans_compte import MOTIF_REFERENCE
from app.utils.demandes_acces.schemas import Commentaire, Raison
from app.utils.types_acces import TYPES_ACCES


def _type_connu(v: str) -> str:
    #  Cherché dans `TYPES_ACCES`, jamais comparé à des chaînes écrites ici : une
    #  seconde liste des types connus diverge au troisième accès.
    if v not in TYPES_ACCES:
        raise ValueError(f"Type invalide : {' ou '.join(TYPES_ACCES)}")
    return v


#: La clé d'un type d'accès, à la SAISIE (`TYPES_ACCES` : `vigik`, `telecommande`) — ce
#: qu'envoient le site et chaque version publiée des apps. Une lecture garde `str` : une
#: valeur déjà enregistrée reste servie (#4235).
CleTypeAcces = Annotated[str, AfterValidator(_type_connu)]


class _DemandeAcces(CorpsRecu):
    lot_id: int
    type: CleTypeAcces
    #: Le choix du formulaire, sur le site et dans les deux apps.
    quantite: int = Field(default=1, ge=1, le=5)
    #: Perte, vol ou badge supplémentaire (#4370) ; les apps publiées ne l'envoient pas.
    raison: Optional[Raison] = None


class DemandeSaisieIn(_DemandeAcces):
    """Le conseil la saisit au nom de celui qui a besoin du badge : son compte, ou la référence
    de sa fiche s'il n'en a pas — l'un des deux."""

    user_id: Optional[int] = None
    #: `bail-71`, `fichier-34` (`utils/annuaire_sans_compte`).
    fiche_sans_compte: Optional[str] = Field(default=None, pattern=MOTIF_REFERENCE)
    #: Exigée ici : sans elle, l'ancien badge perdu ou volé resterait actif.
    raison: Raison
    #: Lu par le conseil seul.
    commentaire_cs: Optional[Commentaire] = None

    @model_validator(mode="after")
    def _un_seul_demandeur(self):
        if (self.user_id is None) == (self.fiche_sans_compte is None):
            raise ValueError("Choisissez le demandeur")
        return self


class CommandeAccesCreate(_DemandeAcces):
    #: Ce que le demandeur a à dire, lu par lui et par le conseil.
    motif: Optional[str] = None


class CommandeAccesRead(BaseModel):
    id: int
    user_id: int
    lot_id: int
    type: str
    quantite: int
    motif: Optional[str] = None
    statut: str
    cree_le: datetime

    class Config:
        from_attributes = True


class DeclarerBadgeBody(CorpsRecu):
    type: CleTypeAcces
    code: TexteCourt

    @field_validator("code")
    @classmethod
    def _code_present(cls, v: str) -> str:
        code = v.strip()
        if not code:
            raise ValueError("Code vide")
        return code


class BadgeDeclare(BaseModel):
    """Ce que rend la déclaration d'un badge par son porteur."""

    #: La clé du type (`vigik`, `telecommande`).
    type: str
    id: int
    code: str
    #: Une ligne du fichier du syndic a été rattachée au passage.
    import_resolu: bool


class AccesSignalePerdu(BaseModel):
    """Ce que rend le signalement d'une perte : le statut désormais porté."""

    statut: StatutAcces
