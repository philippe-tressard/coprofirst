"""L'export des badges au format de leur import — un fichier par type (#4030).

Une route paramétrée par le descripteur, et non une par routeur d'import : les deux exports
ne diffèrent que par leurs colonnes. Son chemin commence par `/admin/imports`, que
`test_imports_acces_reserves_admin.py` réserve à l'administrateur, comme l'écran qui l'offre.

À distinguer de `parc_export`, la liste que le conseil lit (Espace CS, Badges & accès).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.auth.deps import require_admin
from app.contrat import REPONSE_FICHIER
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.acces.parc import type_acces_demande
from app.utils.export_imports import xlsx_des_badges
from app.utils.export_xlsx import nom_date, reponse_classeur
from app.utils.types_acces import TypeAcces

router = APIRouter()


@router.get(
    "/admin/imports-export/{type_cle}",
    response_class=StreamingResponse,
    responses=REPONSE_FICHIER,
)
def exporter_au_format_d_import(
    _: Utilisateur = Depends(require_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """Les badges d'un type tels qu'ils sont aujourd'hui, dans les colonnes de l'import."""
    return reponse_classeur(
        xlsx_des_badges(session, type_acces), nom_date(f"import-{type_acces.cle}")
    )
