"""L'appairage d'une TV (RFC 8628) — et ce qui reste de l'écran de hall, coupé (#3183).

## Ce qui sert

La TV demande un code (`POST /ecrans/appairage`), puis l'échange contre son jeton
(`POST /ecrans/appairage/jeton`) : publics, plafonnés, ils ne révèlent rien de
l'installation (`auth/appairage_ecran`). La personne confirme le code depuis son profil
(`routers/televisions`), et le jeton rendu porte la portée « tv ».

## Ce qui ne sert plus

L'écran de hall — appairé par le conseil, lisant les affiches de son périmètre (#2770) —
est COUPÉ depuis #3183 (décision du 29/11/2026) : la TV d'un compte l'a remplacé
(#3182). Ses jetons sont révoqués (migration 0357, lignes gardées), sa portée a quitté
`auth/jetons_appareil.PORTEES`, et sa page de l'Espace CS a disparu du site.

Ses routes restent au CONTRAT tant qu'une app publiée les compile
(`app/contrat/circulation`, la 1.2 de l'app iOS) — le retrait est annoncé
(`contrat/retraits.RETRAITS`) et suit le plancher. Elles ne servent plus rien : la liste
du conseil est vide, sa confirmation refuse (410), son retrait ne trouve rien (404), et
les lectures de l'écran rendent 401 (`deps.ecran_de_hall_coupe`) — l'app TV en service
revient alors à son écran d'appairage.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from app.auth import appairage_ecran
from app.auth.deps import ecran_de_hall_coupe, require_cs_or_admin
from app.contrat import REPONSE_FICHIER
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu
from app.utils import horloge
from app.utils.journal_securite import journaliser_securite
from app.utils.limiter import (
    LIMITE_APPAIRAGE,
    LIMITE_INTERROGATION_APPAIRAGE,
    LIMITE_LECTURE_AUTHENTIFIEE,
    LIMITE_SECRET_EPROUVE,
    LIMITE_SESSION,
    limiter,
)
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/ecrans", tags=["ecrans"])

#: Ce que dit l'écran de hall coupé à qui voudrait encore l'appairer ou le retirer.
COUPE = "Les écrans de hall ne sont plus servis — chacun appaire sa TV depuis son profil."


class DemandeAppairage(BaseModel):
    """Ce que la TV affiche et garde — rendu une fois, rien sur l'installation."""

    code_appareil: str
    code_court: str
    expire_dans: int
    intervalle: int


class Interrogation(CorpsRecu):
    model_config = ConfigDict(extra="forbid")

    code_appareil: str = Field(max_length=128)


class JetonEcran(BaseModel):
    """Le jeton de la TV, rendu UNE fois ; à présenter en `Authorization: Bearer`."""

    jeton: str
    expire_le: datetime
    #  Ce que le jeton ouvre : `tv`, les routes de lecture du compte qui l'a confirmé
    #  (`auth/jetons_appareil.PORTEES`, #3182). `ecran` n'est plus émis (#3183).
    portee: Literal["tv"]


# ── Les formes que le contrat garde pour l'écran de hall coupé ──────────────


class Confirmation(CorpsRecu):
    model_config = ConfigDict(extra="forbid")

    code_court: str = Field(max_length=32)
    nom: str = Field(min_length=1, max_length=80)
    perimetre: str = Field(min_length=1, max_length=120)


class AppairageConfirme(BaseModel):
    nom: str
    perimetre: str
    perimetre_libelle: str


class EcranLu(BaseModel):
    id: int
    nom: str
    perimetre: str
    perimetre_libelle: str
    cree_le: datetime
    vu_le: Optional[datetime]
    expire_le: datetime
    echu: bool


class AfficheEcran(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    titre: str
    message: str
    format: str
    images: list[str]
    envoyee_le: Optional[datetime]
    creee_le: datetime


# ── La TV, avant d'être appairée (public) ───────────────────────────────────


@router.post("/appairage", response_model=DemandeAppairage)
@limiter.limit(LIMITE_APPAIRAGE)
def demander_appairage(request: Request, session: Session = Depends(get_session)):
    """La TV demande un code d'appareil et un code court à afficher (RFC 8628)."""
    demande = appairage_ecran.nouvelle_demande(session, horloge.maintenant())
    if demande is None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop d'appairages en attente — réessayez dans quelques minutes.",
        )
    return DemandeAppairage(**demande.__dict__)


@router.post("/appairage/jeton", response_model=JetonEcran)
@limiter.limit(LIMITE_INTERROGATION_APPAIRAGE)
def interroger_appairage(
    request: Request, body: Interrogation, session: Session = Depends(get_session)
):
    """La TV échange son code d'appareil contre son jeton, une fois le code confirmé
    depuis un profil (#3182).

    Sinon 400, et `detail` dit quoi faire : `en_attente` (réinterroger après
    l'intervalle), `ralentir` (l'intervalle a grandi de 5 s), `inconnu` (recommencer).
    """
    tv, brut, raison = appairage_ecran.echanger(session, body.code_appareil, horloge.maintenant())
    if tv is None or brut is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=raison)
    journaliser_securite(
        "television_reliee", acteur_id=tv.utilisateur_id, cible_id=tv.id, detail=f"tv {tv.id}"
    )
    return JetonEcran(jeton=brut, expire_le=tv.expire_le, portee="tv")


# ── L'écran de hall, coupé (#3183) : au contrat tant que la 1.2 circule ──────


@router.get("", response_model=list[EcranLu], deprecated=True)
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def lister_ecrans(request: Request, _: Utilisateur = Depends(require_cs_or_admin)):
    """Aucun écran de hall n'est plus servi : la liste est vide."""
    return []


@router.post("", response_model=AppairageConfirme, status_code=201, deprecated=True)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def confirmer_appairage(
    request: Request, body: Confirmation, _: Utilisateur = Depends(require_cs_or_admin)
):
    """Refusé (410) : la TV s'appaire depuis le profil de chacun (`POST /televisions`)."""
    raise HTTPException(status_code=status.HTTP_410_GONE, detail=COUPE)


@router.delete("/{ecran_id}", status_code=204, response_class=Response, deprecated=True)
@limiter.limit(LIMITE_SESSION)
def retirer_ecran(request: Request, ecran_id: int, _: Utilisateur = Depends(require_cs_or_admin)):
    """Il n'y a plus d'écran de hall à retirer (404)."""
    present_ou_404(None, "Écran introuvable")


@router.get("/moi/affiches", response_model=list[AfficheEcran], deprecated=True)
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def affiches_de_mon_ecran(request: Request, _: None = Depends(ecran_de_hall_coupe)):
    """Toujours 401 : l'écran de hall est coupé (`deps.ecran_de_hall_coupe`)."""
    return []


@router.get(
    "/moi/affiches/{affiche_id}/images/{rang}",
    response_class=FileResponse,
    responses=REPONSE_FICHIER,
    deprecated=True,
)
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def image_d_une_affiche(
    request: Request, affiche_id: int, rang: int, _: None = Depends(ecran_de_hall_coupe)
):
    """Toujours 401 : l'écran de hall est coupé (`deps.ecran_de_hall_coupe`)."""
    present_ou_404(None, "Image introuvable")
