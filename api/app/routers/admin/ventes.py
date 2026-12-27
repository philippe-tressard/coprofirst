"""Enregistrer une vente de lots, et l'annuler — le conseil syndical (#4129).

La fiche du lot montre ses ventes (`fiches`) ; ici, le geste. Le récapitulatif et
l'enregistrement partent de la même préparation (`utils/vente_preparation`) : ce que le conseil
relit est ce qui se fait.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.ventes import Vente
from app.schemas_communs import CorpsRecu
from app.schemas_ventes import (
    ApercuVente,
    LotAVendre,
    VenteEnregistrement,
    VenteSaisie,
)
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404
from app.utils.vente_acheteurs import confirmer_l_acheteur, corriger_le_nom
from app.utils.vente_annulation import annuler
from app.utils.vente_apercu import dire
from app.utils.vente_avis import (
    annoncer_l_annulation,
    annoncer_la_vente,
    destinataires_de_l_annulation,
)
from app.utils.vente_fiche import lots_a_vendre
from app.utils.vente_geste import enregistrer
from app.utils.vente_preparation import preparer

router = APIRouter(prefix="/ventes", tags=["ventes"])


class VenteEnregistree(BaseModel):
    id: int


class ConfirmationAcheteur(CorpsRecu):
    compte_id: int


class NomAcheteur(CorpsRecu):
    """`nom` vide : le nom s'efface."""

    nom: Optional[str] = Field(default=None, max_length=120)
    prenom: Optional[str] = Field(default=None, max_length=120)

    @field_validator("nom", "prenom")
    @classmethod
    def _sans_espaces(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip() or None


@router.get("/lots/{lot_id}", response_model=list[LotAVendre])
def lots_de_la_meme_vente(
    lot_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Ce lot et les autres lots de ses copropriétaires : ceux qu'on peut vendre avec lui."""
    lot = ou_404(session, Lot, lot_id, "Lot")
    return lots_a_vendre(session, lot, langue=langue_de_la_requete(request))


@router.post("/apercu", response_model=ApercuVente)
def apercu_de_la_vente(
    saisie: VenteSaisie,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Tout ce que la vente changerait. N'écrit rien."""
    return dire(session, preparer(session, saisie), langue=langue_de_la_requete(request))


@router.post("", response_model=VenteEnregistree, status_code=201)
def enregistrer_une_vente(
    saisie: VenteEnregistrement,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """La vente, telle que le récapitulatif l'a montrée : 409 si le lot a changé depuis."""
    vente, plan = enregistrer(session, saisie, user)
    annoncer_la_vente(session, background_tasks, vente, plan)
    session.commit()
    return VenteEnregistree(id=vente.id)


@router.post("/{vente_id}/acheteurs/{partie_id}", status_code=204)
def confirmer_un_acheteur(
    vente_id: int,
    partie_id: int,
    corps: ConfirmationAcheteur,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Ce compte est l'acheteur noté par son nom : il reçoit ses lots, et le nom s'efface."""
    vente = ou_404(session, Vente, vente_id, "Vente")
    compte = ou_404(session, Utilisateur, corps.compte_id, "Acheteur")
    confirmer_l_acheteur(session, vente, partie_id, compte, user)
    session.commit()


@router.patch("/{vente_id}/acheteurs/{partie_id}", status_code=204)
def corriger_un_acheteur(
    vente_id: int,
    partie_id: int,
    corps: NomAcheteur,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Le nom d'un acheteur sans compte, corrigé ou effacé à sa demande."""
    vente = ou_404(session, Vente, vente_id, "Vente")
    corriger_le_nom(session, vente, partie_id, corps.nom, corps.prenom, user)
    session.commit()


@router.post("/{vente_id}/annuler", status_code=204)
def annuler_une_vente(
    vente_id: int,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Rend aux personnes et au lot ce que la vente avait changé, si rien n'a bougé depuis."""
    vente = ou_404(session, Vente, vente_id, "Vente")
    qui = destinataires_de_l_annulation(session, vente)
    annuler(session, vente, user)
    annoncer_l_annulation(session, background_tasks, vente, qui)
    session.commit()
