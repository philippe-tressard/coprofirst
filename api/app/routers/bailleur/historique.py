"""L'historique d'un bail, lu par chacun de ceux que ce bail concerne (#3974).

Trois lecteurs, une réponse : le bailleur lit ses baux, le conseil tous, le locataire le
sien, sans les notes. La règle de chacun est dans `auth/appartenance` et
`utils/historique_bail` ; ici, on ne fait que servir.

Un bail supprimé n'a plus de page : son historique se lit par la liste des baux supprimés,
dont chaque ligne le porte entier.
"""

from datetime import datetime
from typing import Iterable, List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlmodel import Session

from app.auth.appartenance import exiger_bail_du_bailleur, exiger_bail_du_locataire
from app.auth.deps import (
    est_moderateur,
    get_current_user,
    require_cs_or_admin,
    require_proprietaire,
)
from app.database import get_session
from app.models.bailleur import GesteBail, LocationBail
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils import noms
from app.utils.historique_bail import (
    Ligne,
    baux_supprimes,
    gestes,
    lignes,
    part_du_bailleur,
    part_du_locataire,
    remises,
)
from app.utils.historique_bail_phrases import precisions, titre
from app.utils.langue import langue_de_la_requete
from app.utils.libelles_lot import nom_du_lot
from app.utils.recuperer import ou_404, precharger
from app.utils.ventes import DerniereVente, dernieres_ventes

router = APIRouter()


class GesteBailOut(BaseModel):
    """Une ligne de l'historique : ce qui a été fait, par qui, et quand."""

    texte: str
    #: Ce que l'auteur a écrit pour les deux parties, en texte brut (#4055).
    commentaire: Optional[str] = None
    #: « Date d'entrée : 01/12/2026 → 15/12/2026 », une par champ touché.
    precisions: List[str] = []
    #: L'auteur en clair, « Ancien résident » si son compte est effacé ; vide quand
    #: personne n'a fait le geste à la main.
    auteur: Optional[str] = None
    le: datetime


class BailSupprimeOut(BaseModel):
    """Un bail qui n'existe plus, et ce qui s'y est fait."""

    bail_id: int
    lot_nom: str
    supprime_le: datetime
    historique: List[GesteBailOut]


#: Ces gestes n'ont pas d'auteur quand le système les fait : un badge rendu par la fin du
#: bail, un bail parti avec le compte de son bailleur.
def _sans_auteur(ligne: Ligne) -> bool:
    return ligne.geste == "badge_rendu" or any(
        c["champ"] == "compte_bailleur" for c in ligne.changements
    )


def servir_lignes(session: Session, lues: Iterable[Ligne], langue: str) -> List[GesteBailOut]:
    lues = list(lues)
    acteurs = {
        u.id: u
        for u in precharger(session, Utilisateur, {x.acteur_id for x in lues if x.acteur_id})
    }
    return [
        GesteBailOut(
            texte=titre(x, langue),
            commentaire=x.commentaire,
            precisions=precisions(x, langue),
            auteur=(
                None
                if x.acteur_id is None and _sans_auteur(x)
                else noms.nom_auteur(acteurs.get(x.acteur_id))
            ),
            le=x.le,
        )
        for x in lues
    ]


def _historique(session: Session, bail: LocationBail, langue: str) -> List[GesteBailOut]:
    faits, badges = gestes(session, [bail.id]), remises(session, [bail.id])
    return servir_lignes(session, lignes(faits[bail.id], badges[bail.id]), langue)


def _vendu_le(ventes: dict[int, DerniereVente], lot_id: int) -> Optional[datetime]:
    return ventes[lot_id].enregistree_le if lot_id in ventes else None


def _supprimes(
    session: Session,
    supprimes: List[GesteBail],
    langue: str,
    *,
    bailleur_id: Optional[int] = None,
    locataire_id: Optional[int] = None,
) -> List[BailSupprimeOut]:
    ids = [g.bail_id for g in supprimes]
    faits, badges = gestes(session, ids), remises(session, ids)
    lots = {lot.id: lot for lot in precharger(session, Lot, {g.lot_id for g in supprimes})}
    ventes = dernieres_ventes(session) if bailleur_id is not None else {}
    servis = []
    for g in supprimes:
        du_bail, ses_badges = faits[g.bail_id], badges[g.bail_id]
        if locataire_id is not None:
            lues = part_du_locataire(du_bail, ses_badges, locataire_id)
        elif bailleur_id is not None:
            lues = part_du_bailleur(du_bail, ses_badges, bailleur_id, _vendu_le(ventes, g.lot_id))
        else:
            lues = lignes(du_bail, ses_badges)
        lot = lots.get(g.lot_id)
        servis.append(
            BailSupprimeOut(
                bail_id=g.bail_id,
                lot_nom=nom_du_lot(lot, langue) if lot else "—",
                supprime_le=g.le,
                historique=servir_lignes(session, lues, langue),
            )
        )
    return servis


@router.get("/baux/{bail_id}/historique", response_model=List[GesteBailOut])
def historique_du_bailleur(
    bail_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : tout ce qui s'est fait sur ce bail, le conseil compris — depuis la vente du
    lot s'il l'a acheté occupé (#4129)."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    langue = langue_de_la_requete(request)
    if est_moderateur(user):
        return _historique(session, bail, langue)
    lues = part_du_bailleur(
        gestes(session, [bail.id])[bail.id],
        remises(session, [bail.id])[bail.id],
        user.id,
        _vendu_le(dernieres_ventes(session), bail.lot_id),
    )
    return servir_lignes(session, lues, langue)


@router.get("/arrivants/{bail_id}/historique", response_model=List[GesteBailOut])
def historique_pour_le_conseil(
    bail_id: int,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : tout ce qui s'est fait sur ce bail, qu'il ait un bailleur ou non."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    return _historique(session, bail, langue_de_la_requete(request))


@router.get("/mes-locations/{bail_id}/historique", response_model=List[GesteBailOut])
def historique_du_locataire(
    bail_id: int,
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : ce qui s'est fait sur SON bail, sans les notes du bailleur."""
    bail = exiger_bail_du_locataire(session, bail_id, user)
    lues = part_du_locataire(
        gestes(session, [bail.id])[bail.id], remises(session, [bail.id])[bail.id], user.id
    )
    return servir_lignes(session, lues, langue_de_la_requete(request))


@router.get("/baux-supprimes", response_model=List[BailSupprimeOut])
def mes_baux_supprimes(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : ses baux qui n'existent plus, et leur historique."""
    return _supprimes(
        session,
        baux_supprimes(session, bailleur_id=user.id),
        langue_de_la_requete(request),
        bailleur_id=user.id,
    )


@router.get("/baux-supprimes-du-conseil", response_model=List[BailSupprimeOut])
def baux_supprimes_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : tous les baux supprimés, et leur historique."""
    return _supprimes(session, baux_supprimes(session), langue_de_la_requete(request))


@router.get("/mes-locations-supprimees", response_model=List[BailSupprimeOut])
def mes_locations_supprimees(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : ses baux que le conseil a supprimés, et leur historique."""
    return _supprimes(
        session,
        baux_supprimes(session, locataire_id=user.id),
        langue_de_la_requete(request),
        locataire_id=user.id,
    )
