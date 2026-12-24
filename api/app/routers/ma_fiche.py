"""« Mes lots & accès › Ma fiche » : le dossier d'une personne, lu par elle-même (#4026).

Deux lectures, à tout compte connecté. 🔴 Aucune ne reçoit d'identifiant : le compte est
celui de la SESSION, et il n'y a pas d'autre fiche à demander. Celles des autres restent au
conseil syndical (`routers/admin/fiches`, `require_cs_or_admin`).

Ce que la fiche montre et ne montre pas : l'en-tête d'`admin/fiches_soi_schemas`. Un membre
du conseil lit ici la même version que tout le monde.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.admin.fiches import pdf_d_une_personne
from app.routers.admin.fiches_assemblage import fiche_de_soi
from app.routers.admin.fiches_soi_schemas import MaFiche
from app.utils.langue import langue_de_la_requete, langue_des_envois
from app.utils.limiter import LIMITE_DONNEES_PERSONNELLES, LIMITE_LECTURE_AUTHENTIFIEE, limiter
from app.utils.plan.mes_niveaux import niveaux_de_mes_lots

router = APIRouter(prefix="/ma-fiche", tags=["ma-fiche"])


@router.get("", response_model=MaFiche, summary="Ma fiche")
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def ma_fiche(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    return fiche_de_soi(session, user, langue_de_la_requete(request))


@router.get("/pdf", summary="Ma fiche en PDF")
@limiter.limit(LIMITE_DONNEES_PERSONNELLES)
def exporter_ma_fiche(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    langue = langue_des_envois(user)
    #  Les étages de SES lots, voisins muets : la lecture même de « Mes lots » (#3990).
    niveaux = niveaux_de_mes_lots(session, user.id, langue)
    fiche = fiche_de_soi(session, user, langue)
    return pdf_d_une_personne(session, fiche, langue, "ma-fiche", niveaux)
