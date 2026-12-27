"""Admin — les comptes des personnes parties : les lire, garder ouvert, fermer plus tôt (#4132)."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import StringConstraints
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_communs import TEXTE_COURT_MAX, CorpsRecu
from app.utils.depart_compte import conseil as departs
from app.utils.depart_compte.conseil import DepartLu

router = APIRouter()


class DecisionDepart(CorpsRecu):
    """La personne peut demander pourquoi : le conseil l'écrit."""

    motif: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=TEXTE_COURT_MAX),
    ]


@router.get("/departs", response_model=list[DepartLu])
def lister_departs(
    session: Session = Depends(get_session), _: Utilisateur = Depends(require_cs_or_admin)
):
    """Les comptes que rien ne rattache plus à la copropriété, et ceux fermés après un départ."""
    return departs.lister(session)


@router.put("/departs/{compte_id}/garde", response_model=list[DepartLu])
def garder_ouvert(
    compte_id: int,
    body: DecisionDepart,
    session: Session = Depends(get_session),
    membre: Utilisateur = Depends(require_cs_or_admin),
):
    departs.garder(session, compte_id, body.motif, membre)
    session.commit()
    return departs.lister(session)


@router.delete("/departs/{compte_id}/garde", response_model=list[DepartLu])
def ne_plus_garder_ouvert(
    compte_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    departs.ne_plus_garder(session, compte_id)
    session.commit()
    return departs.lister(session)


@router.post("/departs/{compte_id}/fermer", response_model=list[DepartLu])
def fermer_maintenant(
    compte_id: int,
    body: DecisionDepart,
    taches: BackgroundTasks,
    session: Session = Depends(get_session),
    membre: Utilisateur = Depends(require_cs_or_admin),
):
    departs.fermer(session, compte_id, body.motif, membre, taches)
    return departs.lister(session)
