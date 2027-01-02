"""Rendre un lot, le retirer, commenter — les gestes de la contestation (#4055).

La règle vit dans `utils/retour_lot` ; « ce lot est-il à rendre ? » dans
`auth/appartenance.exiger_lot_a_rendre`. Le locataire rend un lot qu'il loue, avec ou sans
bail ; le bailleur retire un locataire que le fichier du syndic a rattaché sans bail (avec un
bail, il le termine) ; chacun des deux, et le conseil, commente un bail.
"""

from datetime import datetime
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, StringConstraints
from sqlmodel import Session

from app.auth.appartenance import (
    exiger_bail_du_bailleur,
    exiger_bail_du_locataire,
    exiger_lot_a_rendre,
    exiger_lot_du_bailleur,
)
from app.auth.deps import get_current_user, require_cs_or_admin, require_proprietaire
from app.database import get_session
from app.models.bailleur import GesteBail, LocationBail, MotifRetour, NatureGeste
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils.fin_de_bail import mettre_fin
from app.routers.bailleur.historique import GesteBailOut, servir_lignes
from app.schemas_communs import CorpsRecu
from app.utils import noms
from app.utils.historique_bail import Parole, lignes, tracer
from app.utils.langue import langue_de_la_requete
from app.utils.libelles_lot import nom_du_lot
from app.utils.limiter import LIMITE_COMMENTAIRE_LOCATION, limiter
from app.utils.lots_rattaches import rattachements_du_compte
from app.utils.messages_api import traduire
from app.utils.recuperer import ou_404, precharger, present_ou_404
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.retour_lot import (
    avertir_du_retour,
    defaire_le_lien,
    gestes_sans_bail,
    locataires_sans_bail,
    retours_possibles,
)
from app.utils.valeurs import valeur

router = APIRouter()

Commentaire = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class RetourLot(CorpsRecu):
    motif: MotifRetour
    commentaire: Optional[Commentaire] = None


class RetraitLot(CorpsRecu):
    commentaire: Optional[Commentaire] = None


class CommentaireBail(CorpsRecu):
    commentaire: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


class LotARendre(BaseModel):
    """Un lot que ce compte loue, et s'il peut le rendre."""

    lot_id: int
    bail_id: Optional[int] = None
    peut_rendre: bool
    #: Pourquoi il ne le peut pas, dans la langue de qui lit.
    refus: Optional[str] = None


class LocataireSansBail(BaseModel):
    lot_id: int
    lot_nom: str
    locataire_id: int
    locataire_nom_affiche: str


class LotSansBailOut(BaseModel):
    """Ce qui s'est fait sur un lot loué sans bail, pour un locataire."""

    cle: str
    lot_id: int
    lot_nom: str
    #: Vide quand c'est le locataire qui lit.
    locataire: Optional[str] = None
    le: datetime
    historique: List[GesteBailOut]


# ── Le locataire ─────────────────────────────────────────────────────────────


@router.get("/mes-lots-a-rendre", response_model=List[LotARendre])
def mes_lots_a_rendre(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : chaque lot qu'il loue, avec ou sans bail, et s'il peut le rendre."""
    langue = langue_de_la_requete(request)
    return [
        LotARendre(
            lot_id=lot_id,
            bail_id=bail.id if bail else None,
            peut_rendre=refus is None,
            refus=traduire(refus, langue)[0] if refus else None,
        )
        for lot_id, (bail, refus) in retours_possibles(session, user.id).items()
    ]


@router.post("/mes-lots-loues/{lot_id}/rendre", status_code=204)
@limiter.limit(LIMITE_COMMENTAIRE_LOCATION)
def rendre_un_lot(
    request: Request,
    lot_id: int,
    data: RetourLot,
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Locataire : le lot revient à son bailleur, tout de suite, et il en est averti."""
    bail = exiger_lot_a_rendre(session, lot_id, user)
    parole = Parole(data.motif, data.commentaire)
    if bail:
        mettre_fin(session, bail, None, user, parole=parole)
    else:
        defaire_le_lien(session, user.id, lot_id, NatureGeste.rendu_par_locataire, user.id, parole)
    avertir_du_retour(session, ou_404(session, Lot, lot_id, "Lot"), user)
    session.commit()


# ── Le bailleur ──────────────────────────────────────────────────────────────


def _ses_lots(session: Session, user: Utilisateur) -> list[int]:
    return [
        lot.id
        for lot, lien in rattachements_du_compte(session, user.id)
        if valeur(lien.type_lien) in TYPES_COPROPRIETAIRES
    ]


@router.get("/locataires-sans-bail", response_model=List[LocataireSansBail])
def mes_locataires_sans_bail(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : les comptes rattachés à ses lots comme locataires, sans bail."""
    langue = langue_de_la_requete(request)
    trouves = locataires_sans_bail(session, _ses_lots(session, user))
    lots = {lot.id: lot for lot in precharger(session, Lot, {lot_id for lot_id, _ in trouves})}
    return [
        LocataireSansBail(
            lot_id=lot_id,
            lot_nom=nom_du_lot(lots[lot_id], langue),
            locataire_id=compte.id,
            locataire_nom_affiche=noms.nom_affiche(compte.prenom, compte.nom),
        )
        for lot_id, compte in trouves
    ]


@router.post("/lots/{lot_id}/locataires/{locataire_id}/retirer", status_code=204)
@limiter.limit(LIMITE_COMMENTAIRE_LOCATION)
def retirer_un_locataire(
    request: Request,
    lot_id: int,
    locataire_id: int,
    data: RetraitLot,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    """Bailleur : ce locataire, rattaché sans bail, n'a plus ce lot."""
    lot = exiger_lot_du_bailleur(session, lot_id, user)
    trouves = [c for _, c in locataires_sans_bail(session, [lot.id]) if c.id == locataire_id]
    present_ou_404(trouves[0] if trouves else None, "Locataire introuvable")
    parole = Parole(commentaire=data.commentaire)
    defaire_le_lien(session, locataire_id, lot.id, NatureGeste.retire, user.id, parole)
    session.commit()


# ── Commenter un bail : le bailleur, le conseil, le locataire ────────────────


def _commenter(session: Session, bail: LocationBail, user: Utilisateur, texte: str) -> None:
    tracer(session, bail, NatureGeste.commente, user.id, parole=Parole(commentaire=texte))
    session.commit()


@router.post("/baux/{bail_id}/commentaires", status_code=204)
@limiter.limit(LIMITE_COMMENTAIRE_LOCATION)
def commenter_en_bailleur(
    request: Request,
    bail_id: int,
    data: CommentaireBail,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    """Bailleur : un commentaire daté, lu du locataire et du conseil."""
    _commenter(session, exiger_bail_du_bailleur(session, bail_id, user), user, data.commentaire)


@router.post("/arrivants/{bail_id}/commentaires", status_code=204)
@limiter.limit(LIMITE_COMMENTAIRE_LOCATION)
def commenter_en_conseil(
    request: Request,
    bail_id: int,
    data: CommentaireBail,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : un commentaire daté sur ce bail, qu'il ait un bailleur ou non."""
    _commenter(session, ou_404(session, LocationBail, bail_id, "Bail"), user, data.commentaire)


@router.post("/mes-locations/{bail_id}/commentaires", status_code=204)
@limiter.limit(LIMITE_COMMENTAIRE_LOCATION)
def commenter_en_locataire(
    request: Request,
    bail_id: int,
    data: CommentaireBail,
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Locataire : un commentaire daté sur SON bail, lu du bailleur et du conseil."""
    _commenter(session, exiger_bail_du_locataire(session, bail_id, user), user, data.commentaire)


# ── L'historique des lots loués sans bail ────────────────────────────────────
#  Deux listes par lecteur, une seule règle de lecture (`retour_lot.gestes_sans_bail`) : les lots
#  rendus ou retirés, que les apps publiées titrent ainsi ; et le reste, que le conseil a décidé
#  (#4485).


def _servir_sans_bail(
    session: Session, faits: List[GesteBail], langue: str, *, nommer: bool
) -> List[LotSansBailOut]:
    groupes: dict[tuple, List[GesteBail]] = {}
    for g in faits:
        groupes.setdefault((g.lot_id, g.locataire_id), []).append(g)
    lots = {lot.id: lot for lot in precharger(session, Lot, {g.lot_id for g in faits})}
    ids = {g.locataire_id for g in faits if g.locataire_id}
    comptes = {u.id: u for u in precharger(session, Utilisateur, ids)}
    return [
        LotSansBailOut(
            cle=f"{lot_id}:{locataire_id or ''}",
            lot_id=lot_id,
            lot_nom=nom_du_lot(lots[lot_id], langue) if lot_id in lots else "—",
            locataire=noms.nom_auteur(comptes.get(locataire_id)) if nommer else None,
            le=du_lot[0].le,
            historique=servir_lignes(session, lignes(du_lot, []), langue),
        )
        for (lot_id, locataire_id), du_lot in groupes.items()
    ]


def _sur_ses_lots(session: Session, user: Utilisateur, *, retours: bool) -> List[GesteBail]:
    return gestes_sans_bail(
        session, lot_ids=_ses_lots(session, user), lecteur_id=user.id, retours=retours
    )


@router.get("/lots-rendus", response_model=List[LotSansBailOut])
def lots_rendus_au_bailleur(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : les retours et retraits de ses lots loués sans bail."""
    faits = _sur_ses_lots(session, user, retours=True)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=True)


@router.get("/lots-rendus-du-conseil", response_model=List[LotSansBailOut])
def lots_rendus_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : les retours et retraits de tous les lots loués sans bail."""
    faits = gestes_sans_bail(session)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=True)


@router.get("/mes-lots-rendus", response_model=List[LotSansBailOut])
def mes_lots_rendus(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : les lots loués sans bail qu'il a rendus, ou qu'on lui a retirés."""
    faits = gestes_sans_bail(session, locataire_id=user.id)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=False)


@router.get("/lots-sans-bail", response_model=List[LotSansBailOut])
def decisions_lues_du_bailleur(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : ce que le conseil a décidé sur ses lots loués sans bail."""
    faits = _sur_ses_lots(session, user, retours=False)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=True)


@router.get("/lots-sans-bail-du-conseil", response_model=List[LotSansBailOut])
def decisions_lues_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : ce qu'il a décidé sur tous les lots loués sans bail."""
    faits = gestes_sans_bail(session, retours=False)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=True)


@router.get("/mes-lots-sans-bail", response_model=List[LotSansBailOut])
def decisions_lues_du_locataire(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : ce que le conseil a décidé sur les lots qu'il loue sans bail."""
    faits = gestes_sans_bail(session, locataire_id=user.id, retours=False)
    return _servir_sans_bail(session, faits, langue_de_la_requete(request), nommer=False)
