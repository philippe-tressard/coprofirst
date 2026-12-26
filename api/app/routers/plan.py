"""Le plan des lots : situer la résidence, rattacher les contours, tourner le plan (#3930).

Spec `specs/architecture/plan-des-lots.md` (D29), étape 1. Lire le plan est ouvert au conseil
et à l'administration, comme le schéma en coupe ; le situer et le régler reviennent à
l'administration seule.

Situer se fait en deux temps, chacun à la demande : les parcelles autour de l'adresse
(`POST /plan/parcelles`), puis les bâtiments des parcelles choisies (`POST /plan/situer`). Les
appels aux services de l'IGN attendent sur la boucle ; la base se lit et s'écrit dans le pool de
fils (#3481) : aucune session n'est touchée dans une coroutine.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import Field, field_validator
from sqlmodel import Session, select

from app.auth.deps import require_admin, require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Batiment, Copropriete
from app.models.core import Utilisateur
from app.models.plan import PlanBatiment, PlanRepere
from app.schemas_communs import CorpsRecu
from app.utils.config_site import config_site
from app.utils.langue import langue_de_la_requete
from app.utils.plan import geo, sources
from app.utils.plan.lecture import (
    CandidatsPlan,
    PlanResidence,
    candidats_a_l_ecran,
    enregistrer,
    lire_plan,
)
from app.utils.recuperer import ou_404, present_ou_404
from app.utils.services import SERVICE_PLAN_CADASTRE, cle_actif, service_actif

router = APIRouter(prefix="/plan", tags=["plan"])

#: L'identifiant cadastral d'une parcelle (`idu`) : commune, préfixe, section, numéro.
IDU = re.compile(r"^[0-9A-Z]{5}[0-9]{3}[0-9A-Z]{2}[0-9]{4}$")


class ChoixParcelles(CorpsRecu):
    parcelles: list[str] = Field(min_length=1, max_length=5)

    @field_validator("parcelles")
    @classmethod
    def _idus(cls, valeurs: list[str]) -> list[str]:
        if not all(IDU.match(v) for v in valeurs):
            raise ValueError("Identifiant de parcelle invalide")
        return list(dict.fromkeys(valeurs))


class Angle(CorpsRecu):
    angle: float = Field(ge=-360, le=360)


class RattachementContour(CorpsRecu):
    batiment_id: int | None = None


def _adresse_si_service_actif(session: Session) -> str:
    """L'adresse de la copropriété — ou le refus d'un service coupé."""
    cfg = config_site(session, cle_actif(SERVICE_PLAN_CADASTRE))
    if not service_actif(cfg, SERVICE_PLAN_CADASTRE):
        raise HTTPException(
            400, "Le plan par le cadastre est coupé : activez-le dans Admin › Services."
        )
    copro = session.exec(select(Copropriete)).first()
    return copro.adresse if copro else ""


def _refus(exc: sources.SituationImpossible) -> HTTPException:
    """Une phrase entière par raison, écrite ici pour que le catalogue des refus la tienne
    (#3491) ; les services muets donnent un 502, le reste est à corriger chez nous (400)."""
    r = sources.SituationImpossible
    if exc.raison == r.EN_DEMO:
        return HTTPException(400, "La démonstration n'interroge pas le cadastre.")
    if exc.raison == r.SANS_ADRESSE:
        return HTTPException(
            400, "L'adresse de la copropriété n'est pas renseignée : saisissez-la dans sa fiche."
        )
    if exc.raison == r.INJOIGNABLE:
        return HTTPException(
            502, "Les services de l'IGN ne répondent pas. Réessayez dans un moment."
        )
    if exc.raison == r.ADRESSE_INCONNUE:
        return HTTPException(
            400, "La Base adresse nationale ne reconnaît pas l'adresse de la copropriété."
        )
    if exc.raison == r.SANS_PARCELLE:
        return HTTPException(400, "Aucune parcelle cadastrale autour de l'adresse.")
    if exc.raison == r.SANS_BATIMENT:
        return HTTPException(400, "Aucun bâtiment sur les parcelles choisies.")
    return HTTPException(
        400, "Une parcelle choisie n'est plus autour de l'adresse. Relisez les parcelles."
    )


@router.get("", response_model=PlanResidence)
def lire(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le plan de la résidence : parcelles et contours des bâtiments, prêts à tracer."""
    return lire_plan(session, langue_de_la_requete(request))


@router.post("/parcelles", response_model=CandidatsPlan)
async def parcelles(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Les parcelles autour de l'adresse de la copropriété, la plus probable proposée."""
    adresse = await run_in_threadpool(_adresse_si_service_actif, session)
    try:
        trouves = await sources.candidats(adresse)
    except sources.SituationImpossible as exc:
        raise _refus(exc) from exc
    return candidats_a_l_ecran(trouves)


def _enregistrer_et_lire(session: Session, situation: sources.Situation, langue: str):
    enregistrer(session, situation)
    return lire_plan(session, langue)


@router.post("/situer", response_model=PlanResidence)
async def situer(
    choix: ChoixParcelles,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Lit les bâtiments des parcelles choisies et les enregistre comme contours du plan."""
    langue = langue_de_la_requete(request)
    adresse = await run_in_threadpool(_adresse_si_service_actif, session)
    try:
        situation = await sources.situer(adresse, choix.parcelles)
    except sources.SituationImpossible as exc:
        raise _refus(exc) from exc
    return await run_in_threadpool(_enregistrer_et_lire, session, situation, langue)


@router.put("/angle", response_model=PlanResidence)
def tourner(
    corps: Angle,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """L'angle dont on tourne le plan pour le montrer."""
    repere = present_ou_404(
        session.exec(select(PlanRepere)).first(), "La résidence n'est pas encore située."
    )
    repere.angle = geo.normaliser_angle(corps.angle)
    session.add(repere)
    session.commit()
    return lire_plan(session, langue_de_la_requete(request))


@router.put("/contours/{contour_id}", response_model=PlanResidence)
def rattacher(
    contour_id: int,
    corps: RattachementContour,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Rattache un contour à un bâtiment de la base, ou l'en détache (`batiment_id` nul)."""
    contour = ou_404(session, PlanBatiment, contour_id, "Contour")
    if corps.batiment_id is not None:
        ou_404(session, Batiment, corps.batiment_id, "Bâtiment")
    contour.batiment_id = corps.batiment_id
    session.add(contour)
    session.commit()
    return lire_plan(session, langue_de_la_requete(request))
