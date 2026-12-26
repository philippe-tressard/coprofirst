"""Admin — l'arrivée ou l'achat déclaré par une personne : la lire, la compléter, la traiter (#4130)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_arrivee import ArriveeDuConseil, ArriveeSaisie, BienTraite, SocieteConfirmee
from app.utils import arrivee_declaree
from app.utils.arrivee_lecture import lire_pour_le_conseil
from app.utils.arrivee_societe import confirmer
from app.utils.journal_securite import journaliser_securite
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404

router = APIRouter()


def _lire(session: Session, user_id: int, request: Request) -> ArriveeDuConseil:
    compte = ou_404(session, Utilisateur, user_id, "Utilisateur")
    return lire_pour_le_conseil(session, compte, langue_de_la_requete(request))


@router.get("/utilisateurs/{user_id}/arrivee", response_model=ArriveeDuConseil)
def lire_arrivee(
    user_id: int,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    return _lire(session, user_id, request)


@router.put("/utilisateurs/{user_id}/arrivee", response_model=ArriveeDuConseil)
def completer_arrivee(
    user_id: int,
    body: ArriveeSaisie,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Le conseil complète ou corrige ce que la personne a répondu."""
    compte = ou_404(session, Utilisateur, user_id, "Utilisateur")
    arrivee_declaree.enregistrer(session, compte, body)
    session.commit()
    return _lire(session, user_id, request)


@router.post("/utilisateurs/{user_id}/arrivee/traiter", response_model=ArriveeDuConseil)
def traiter_arrivee(
    user_id: int,
    body: BienTraite,
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Un bien est réglé ; le dernier efface la date, les biens et l'achat à plusieurs."""
    arrivee = arrivee_declaree.arrivee_de(session, user_id)
    if arrivee is None:
        raise HTTPException(404, "Cette personne n'a rien déclaré")
    arrivee_declaree.traiter(session, arrivee, body.bien_id)
    session.commit()
    return _lire(session, user_id, request)


@router.post("/utilisateurs/{user_id}/societe/confirmer", response_model=ArriveeDuConseil)
def confirmer_societe(
    user_id: int,
    body: SocieteConfirmee,
    request: Request,
    session: Session = Depends(get_session),
    conseil: Utilisateur = Depends(require_cs_or_admin),
):
    """Ces lignes du fichier, au nom de la société déclarée, sont bien les lots de ce compte."""
    compte = ou_404(session, Utilisateur, user_id, "Utilisateur")
    lots = confirmer(session, compte, body.import_ids)
    session.commit()
    journaliser_securite(
        "rattachement_societe",
        acteur_id=conseil.id,
        cible_id=user_id,
        detail="lots " + ",".join(str(i) for i in lots),
    )
    return _lire(session, user_id, request)
