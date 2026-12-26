"""Admin — l'arrivée ou l'achat déclaré par une personne : la lire, la compléter, la traiter (#4130)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_arrivee import ArriveeDuConseil, ArriveeSaisie
from app.schemas_communs import CorpsRecu
from app.utils import arrivee_declaree
from app.utils.arrivee_lecture import lire_pour_le_conseil, version_de
from app.utils.arrivee_societe import confirmer, recevoir
from app.utils.comptes import est_en_attente
from app.utils.journal_securite import journaliser_securite
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404, present_ou_404

router = APIRouter()


class ArriveeCompletee(ArriveeSaisie):
    """Ce que le conseil enregistre — sur les réponses qu'il a LUES."""

    #: `version` telle que lue. Effacées ou corrigées depuis par la personne, ses réponses ne
    #: reviennent pas de l'écran resté ouvert du conseil.
    version: str = Field(default="", max_length=64)


class BienTraite(CorpsRecu):
    """`bien_id` vide : toute la déclaration, biens restants compris."""

    bien_id: Optional[int] = None


class SocieteConfirmee(CorpsRecu):
    import_ids: list[int] = Field(min_length=1, max_length=100)


def _lire(session: Session, utilisateur_id: int, request: Request) -> ArriveeDuConseil:
    compte = ou_404(session, Utilisateur, utilisateur_id, "Utilisateur")
    return lire_pour_le_conseil(session, compte, langue_de_la_requete(request))


@router.get("/utilisateurs/{utilisateur_id}/arrivee", response_model=ArriveeDuConseil)
def lire_arrivee(
    utilisateur_id: int,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    return _lire(session, utilisateur_id, request)


@router.put("/utilisateurs/{utilisateur_id}/arrivee", response_model=ArriveeDuConseil)
def completer_arrivee(
    utilisateur_id: int,
    body: ArriveeCompletee,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Le conseil complète ou corrige ce que la personne a répondu."""
    compte = ou_404(session, Utilisateur, utilisateur_id, "Utilisateur")
    if not compte.actif and not est_en_attente(compte):
        raise HTTPException(409, "Ce compte est fermé : ses réponses ne se complètent plus")
    if body.version != version_de(session, utilisateur_id):
        raise HTTPException(409, "Cette personne a changé ses réponses : rechargez la page")
    recevoir(session, compte, body, par_le_conseil=True)
    session.commit()
    return _lire(session, utilisateur_id, request)


@router.post("/utilisateurs/{utilisateur_id}/arrivee/traiter", response_model=ArriveeDuConseil)
def traiter_arrivee(
    utilisateur_id: int,
    body: BienTraite,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Un bien est réglé ; le dernier efface la date, les biens et l'achat à plusieurs."""
    arrivee = present_ou_404(
        arrivee_declaree.arrivee_de(session, utilisateur_id), "Cette personne n'a rien déclaré"
    )
    arrivee_declaree.traiter(session, arrivee, body.bien_id)
    session.commit()
    return _lire(session, utilisateur_id, request)


@router.post("/utilisateurs/{utilisateur_id}/societe/confirmer", response_model=ArriveeDuConseil)
def confirmer_societe(
    utilisateur_id: int,
    body: SocieteConfirmee,
    request: Request,
    session: Session = Depends(get_session),
    conseil: Utilisateur = Depends(require_cs_or_admin),
):
    """Ces lignes du fichier, au nom de la société déclarée, sont bien les lots de ce compte."""
    compte = ou_404(session, Utilisateur, utilisateur_id, "Utilisateur")
    lots = confirmer(session, compte, body.import_ids)
    session.commit()
    if lots:
        journaliser_securite(
            "rattachement_societe",
            acteur_id=conseil.id,
            cible_id=utilisateur_id,
            detail="lots " + ",".join(str(i) for i in lots),
        )
    return _lire(session, utilisateur_id, request)
