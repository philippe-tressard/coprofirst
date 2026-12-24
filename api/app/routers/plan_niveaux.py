"""Le plan des lots : dessiner ses niveaux, les lire, les contrôler (#3931).

Spec `specs/architecture/plan-des-lots.md` (D29), étape 2. Lire un niveau est ouvert au conseil et
à l'administration, comme le reste du plan ; le dessiner et lire les contrôles reviennent à
l'administration seule. Chacun lit les niveaux de SES lots, voisins muets (`/mes-niveaux`, #3990).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.deps import get_current_user, require_admin, require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Batiment
from app.models.core import Utilisateur
from app.models.plan import NATURES_DE_CAGE, PlanNiveau, PlanZone
from app.utils.langue import langue_de_la_requete
from app.utils.plan import atelier
from app.utils.plan.controles import ControlesPlan, controler
from app.utils.plan.mes_niveaux import NiveauDeMesLots, niveaux_de_mes_lots
from app.utils.plan.niveaux import (
    AtelierNiveau,
    NiveauPlan,
    NiveauResume,
    atelier_du_niveau,
    contours_du_batiment,
    lire_niveau,
    liste_des_niveaux,
)
from app.utils.plan.decoupage import PlaceInsuffisante
from app.utils.plan.proposition import DecoupageDemande, DecoupagePropose, proposer
from app.utils.recuperer import ou_404

router = APIRouter(prefix="/plan", tags=["plan"])

NIVEAU = "Niveau"
REFERENCE_INCONNUE = "Un lot ou une circulation du plan n'existe plus."


@router.get("/niveaux", response_model=list[NiveauResume])
def lister(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les niveaux dessinés, et les lots de chacun."""
    return liste_des_niveaux(session, langue_de_la_requete(request))


@router.get("/mes-niveaux", response_model=list[NiveauDeMesLots])
def mes_niveaux(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les niveaux où se trouvent mes lots ; les autres lots y sont muets.

    Aucun identifiant n'est reçu : il n'y a pas d'autre lot à demander.
    """
    return niveaux_de_mes_lots(session, user.id, langue_de_la_requete(request))


@router.get("/controles", response_model=ControlesPlan)
def controles(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Ce qui ne tombe pas juste dans le plan : des alertes, jamais des refus."""
    return controler(session, langue_de_la_requete(request))


@router.get("/niveaux/{niveau_id}", response_model=NiveauPlan)
def lire(
    niveau_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Un niveau et ses zones, prêts à tracer."""
    niveau = ou_404(session, PlanNiveau, niveau_id, NIVEAU)
    return lire_niveau(session, niveau, langue_de_la_requete(request))


@router.get("/niveaux/{niveau_id}/atelier", response_model=AtelierNiveau)
def ouvrir_l_atelier(
    niveau_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le niveau, et ce que l'éditeur propose : lots à placer, circulations, natures."""
    niveau = ou_404(session, PlanNiveau, niveau_id, NIVEAU)
    return atelier_du_niveau(session, niveau, langue_de_la_requete(request))


@router.post("/niveaux", response_model=NiveauResume, status_code=201)
def creer(
    corps: atelier.NiveauNeuf,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Un niveau au contour de son bâtiment, ou la copie d'un autre sans ses lots."""
    if corps.batiment_id is not None:
        ou_404(session, Batiment, corps.batiment_id, "Bâtiment")
    elif corps.etage >= 0:
        raise HTTPException(400, "Un niveau commun à plusieurs bâtiments est un sous-sol.")
    if atelier.niveau_existe(session, corps):
        raise HTTPException(409, "Ce niveau est déjà dessiné.")
    batis = contours_du_batiment(session, corps.batiment_id)
    if not batis:
        raise HTTPException(
            400, "Rattachez d'abord un contour à ce bâtiment, dans « Plan de la résidence »."
        )
    modele = None
    if corps.copier_de is not None:
        modele = ou_404(session, PlanNiveau, corps.copier_de, NIVEAU)
        if modele.batiment_id != corps.batiment_id:
            raise HTTPException(400, "Un niveau se copie dans son bâtiment seulement.")
    niveau = atelier.creer_niveau(session, corps, batis, modele)
    langue = langue_de_la_requete(request)
    return next(n for n in liste_des_niveaux(session, langue) if n.id == niveau.id)


@router.put("/niveaux/{niveau_id}", response_model=NiveauPlan)
def enregistrer(
    niveau_id: int,
    corps: atelier.NiveauSaisi,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Remplace le dessin du niveau par celui de l'éditeur."""
    niveau = ou_404(session, PlanNiveau, niveau_id, NIVEAU)
    try:
        atelier.enregistrer_niveau(session, niveau, corps)
    except atelier.NiveauDepasse as exc:
        raise HTTPException(
            409, "Ce niveau a été modifié entre-temps. Rechargez-le avant d'enregistrer."
        ) from exc
    except atelier.ReferenceInconnue as exc:
        raise HTTPException(400, REFERENCE_INCONNUE) from exc
    return lire_niveau(session, niveau, langue_de_la_requete(request))


@router.post("/niveaux/{niveau_id}/decoupage", response_model=DecoupagePropose)
def proposer_un_decoupage(
    niveau_id: int,
    corps: DecoupageDemande,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Un découpage du dessin reçu, d'après les tantièmes. Rien n'est enregistré."""
    niveau = ou_404(session, PlanNiveau, niveau_id, NIVEAU)
    try:
        return proposer(session, niveau, corps, langue_de_la_requete(request))
    except PlaceInsuffisante as exc:
        raise HTTPException(
            400, "La place manque pour ces lots : changez-en un de côté, ou retirez-le."
        ) from exc
    except atelier.ReferenceInconnue as exc:
        raise HTTPException(400, REFERENCE_INCONNUE) from exc


@router.delete("/niveaux/{niveau_id}", status_code=204)
def supprimer(
    niveau_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Retire un niveau et ses zones. Les lots n'y perdent rien : le plan les illustre."""
    session.delete(ou_404(session, PlanNiveau, niveau_id, NIVEAU))
    session.commit()


@router.post("/zones/{zone_id}/reporter", response_model=NiveauPlan)
def reporter(
    zone_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Pose une cage à la même place sur tous les niveaux qu'elle traverse."""
    zone = ou_404(session, PlanZone, zone_id, "Zone")
    if zone.nature not in NATURES_DE_CAGE:
        raise HTTPException(400, "Seule une cage se reporte d'un niveau à l'autre.")
    atelier.reporter_cage(session, zone)
    niveau = ou_404(session, PlanNiveau, zone.niveau_id, NIVEAU)
    return lire_niveau(session, niveau, langue_de_la_requete(request))
