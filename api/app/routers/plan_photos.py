"""Le plan des lots : les photos des sous-sols et de leurs places (#3856).

Mêmes lecteurs que le schéma en coupe qui les montre : le conseil et l'administration. Ce sont
eux aussi qui les déposent.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils.plan import photos
from app.utils.plan.photos import PHOTOS_MAX
from app.utils.recuperer import ou_404

#: Monté par `plan_niveaux`, qui porte le préfixe `/plan`.
router = APIRouter()


@router.post("/photos", response_model=photos.PhotosCible)
def retoucher(
    corps: photos.RetouchePhotos,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Ajoute et retire des photos d'un sous-sol (`etage`) ou d'un de ses lots (`lot_id`)."""
    if (corps.etage is None) == (corps.lot_id is None):
        raise HTTPException(400, "Désignez un sous-sol ou une place, pas les deux.")
    if corps.lot_id is not None:
        ou_404(session, Lot, corps.lot_id, "Lot")
    if corps.ajouter and not photos.cible_du_sous_sol(session, corps):
        raise HTTPException(400, "Les photos sont celles d'un sous-sol ou d'une de ses places.")
    try:
        return photos.PhotosCible(photos=photos.retoucher(session, corps))
    except photos.TropDePhotos as exc:
        raise HTTPException(400, f"Pas plus de {PHOTOS_MAX} photos à cet endroit.") from exc
