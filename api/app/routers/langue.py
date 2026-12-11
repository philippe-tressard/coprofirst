"""La langue de l'interface et le glossaire de la copropriété — deux lectures publiques (#3296).

- `GET /langue` : la langue qui s'applique à cette requête — le choix du compte s'il y
  en a un, sinon l'en-tête `Accept-Language`, sinon le français (`utils/langue`). Un
  visiteur non connecté la lit aussi : l'écran de connexion se rend avant tout compte.
- `GET /glossaire` : le vocabulaire de copropriété, en français et en anglais, tel que
  `api/app/contrat/glossaire.json` le publie (`contrat/glossaire`), avec sa version.
  Les deux langues partent ensemble : la réponse ne dépend pas de la requête.

Ni l'une ni l'autre ne dit rien de la copropriété servie ni d'un résident.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.auth.deps import utilisateur_ou_anonyme
from app.contrat import glossaire
from app.models.core import Utilisateur
from app.utils import langue

router = APIRouter(tags=["langue"])


class LangueServie(BaseModel):
    #  La langue qui s'applique à cette requête.
    langue: str
    #  Le choix du compte (`None` : suivre l'appareil, ou visiteur).
    choix: Optional[str] = None
    langues: list[str]
    par_defaut: str


@router.get("/langue", response_model=LangueServie)
def langue_servie(
    request: Request,
    response: Response,
    user: Utilisateur | None = Depends(utilisateur_ou_anonyme),
):
    #  La réponse change avec l'en-tête et la session : aucun cache partagé ne la garde.
    response.headers["Vary"] = "Accept-Language, Cookie, Authorization"
    response.headers["Cache-Control"] = "private, no-store"
    return LangueServie(
        langue=langue.langue_effective(user, request.headers.get("accept-language")),
        choix=user.langue if user is not None else None,
        langues=list(langue.LANGUES),
        par_defaut=langue.LANGUE_PAR_DEFAUT,
    )


class TermeServi(BaseModel):
    fr: str
    en: str
    quoi: str
    #  Facultatifs (#3344) : absents de la réponse quand le terme n'en a pas.
    court: Optional[str] = None
    note: Optional[str] = None
    retirees: Optional[list[str]] = None


class GlossaireServi(BaseModel):
    format: int
    version: str
    termes: dict[str, TermeServi]


@router.get("/glossaire", response_model=GlossaireServi, response_model_exclude_none=True)
def glossaire_servi():
    return glossaire.SERVI
