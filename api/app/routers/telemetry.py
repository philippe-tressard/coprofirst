"""Router telemetry — le tableau de bord de l'administrateur.

La COLLECTE (`POST /telemetry/collect`, publique) vit dans `telemetry_collecte.py`
depuis le 28/09/2026 (#779) : écrire et lire sont deux notions, et ce fichier
dépassait 500 lignes. Les LECTURES — quatre portées et un filtre — vivent dans
`utils/telemetrie_tableau` depuis le 03/10/2026 : trois portées tenaient déjà
300 lignes ici, la quatrième et le filtre auraient repassé le plafond.
"""

from fastapi import APIRouter, Depends, Query, Request
from sqlmodel import Session

from app.auth.deps import require_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.telemetry_schemas import TableauTelemetrie
from app.utils import horloge
from app.utils.langue import langue_de_la_requete
from app.utils.telemetrie_calculs import _palmares
from app.utils.telemetrie_lecture import premier_jour_de_la_portee_mois
from app.utils.telemetrie_tableau import fiches_utilisateurs, tableau, top_utilisateurs

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.get("/dashboard", response_model=TableauTelemetrie)
def dashboard(
    request: Request,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
    scope: str = Query("jour", pattern="^(jour|mois|annee|total)$"),
    gestionnaire: str = Query("avec", pattern="^(avec|sans)$"),
):
    """Les statistiques agrégées du tableau de bord admin, par portée.

    scope=jour   → aujourd'hui (évènements bruts)
    scope=mois   → 30 jours (agrégat journalier)
    scope=annee  → 12 derniers mois (agrégat mensuel + mois en cours)
    scope=total  → 10 ans, par année
    gestionnaire=sans → sans les vues du gestionnaire du site, si le filtre est proposé
    """
    return tableau(session, scope, gestionnaire, langue_de_la_requete(request))


@router.get("/users-active")
def users_active(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_admin),
):
    """Top utilisateurs actifs sur les 30 derniers jours."""
    premier_jour = premier_jour_de_la_portee_mois(horloge.aujourd_hui())
    rows = top_utilisateurs(session, horloge.debut_du_jour_utc(premier_jour))
    fiches = fiches_utilisateurs(session, rows)
    return [{"user_id": r[0], **ligne} for r, ligne in zip(rows, _palmares(rows, fiches))]
