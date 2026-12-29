"""Admin — les locataires d'un même lot : le second qui se déclare, ceux qui se sont suivis (#4323)."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils import locataires_successifs
from app.utils.langue import langue_de_la_requete
from app.utils.locataires_successifs import LocatairesDuLot
from app.utils.second_locataire import conseil, gestes
from app.utils.second_locataire.conseil import SecondLocataireLu

router = APIRouter()


class DeuxLocataires(CorpsRecu):
    """Les deux `ref` que la liste a servies."""

    ancien: TexteCourt
    nouveau: TexteCourt


class DepartDeLocataire(DeuxLocataires):
    #: Celui des deux qui est parti.
    parti: TexteCourt
    #: Vide : aujourd'hui.
    date_sortie: Optional[date] = None


@router.get("/seconds-locataires", response_model=list[SecondLocataireLu])
def lister_seconds_locataires(
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Deux locataires d'un même logement : du même foyer, l'un à la place de l'autre, ou à dire."""
    return conseil.lister(session, langue_de_la_requete(request))


@router.post("/seconds-locataires/meme-foyer", response_model=list[SecondLocataireLu])
def confirmer_le_meme_foyer(
    request: Request,
    body: DeuxLocataires,
    session: Session = Depends(get_session),
    membre: Utilisateur = Depends(require_cs_or_admin),
):
    """Ils vivent ensemble : le second reçoit le lot s'il ne l'avait pas."""
    gestes.meme_foyer(session, body.ancien, body.nouveau, membre)
    session.commit()
    return conseil.lister(session, langue_de_la_requete(request))


@router.post("/seconds-locataires/depart", response_model=list[SecondLocataireLu])
def enregistrer_le_depart(
    request: Request,
    body: DepartDeLocataire,
    session: Session = Depends(get_session),
    membre: Utilisateur = Depends(require_cs_or_admin),
):
    """L'un des deux est parti : ses baux se terminent, ses badges vont à celui qui reste."""
    gestes.depart(session, body.ancien, body.nouveau, body.parti, body.date_sortie, membre)
    session.commit()
    return conseil.lister(session, langue_de_la_requete(request))


@router.get("/locataires-successifs", response_model=list[LocatairesDuLot])
def lister_locataires_successifs(
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Chaque lot qui a changé de locataire, et ceux qui l'ont loué."""
    return locataires_successifs.lister(session, langue_de_la_requete(request))
