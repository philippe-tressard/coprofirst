"""Les TV de la personne connectée — appairer, lister, retirer (#3182).

Appelé depuis le PROFIL, sur le site, l'iPhone ou Android, par tout compte connecté quel
que soit son profil : ces routes prennent la session (`get_current_user`), qu'aucun jeton
d'appareil n'ouvre. La TV, elle, ne lit que ce que sa portée ouvre
(`auth/jetons_appareil.PORTEES["tv"]`) : les routes de lecture du compte, en GET seul.

Le parcours d'appairage est celui de l'écran de hall (RFC 8628, `auth/appairage_ecran`) :
la TV demande un code (`POST /ecrans/appairage`), la personne le saisit ici avec un nom,
la TV reçoit son jeton (`POST /ecrans/appairage/jeton`, portée `tv`). Rien ici ne rend de
jeton : la liste ne le répète jamais, et seule la personne voit et retire ses TV — le
conseil ne les voit pas. Les règles propres à la TV vivent dans `auth/jetons_tv`.
"""

from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from app.auth import appairage_ecran
from app.auth.appartenance import appareil_du_compte
from app.auth.deps import get_current_user
from app.auth.jetons_tv import TELEVISIONS_PAR_COMPTE, place_pour_une_television
from app.auth.televisions_avis import prevenir_de_l_appairage
from app.database import get_session
from app.models.core import Utilisateur
from app.models.ecrans import Television
from app.schemas_communs import CorpsRecu
from app.utils import horloge
from app.utils.journal_securite import journaliser_securite
from app.utils.limiter import LIMITE_PREFERENCE, LIMITE_SECRET_EPROUVE, limiter
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/televisions", tags=["televisions"])


class TelevisionDemandee(CorpsRecu):
    """Ce que le profil envoie : le code affiché par la TV, et le nom qu'on lui donne."""

    model_config = ConfigDict(extra="forbid")

    code_court: str = Field(max_length=32)
    nom: str = Field(min_length=1, max_length=80)


class TelevisionConfirmee(BaseModel):
    """Ce que deviendra la TV : elle naît quand elle relève son jeton."""

    nom: str


class TelevisionLue(BaseModel):
    """Une TV de la personne, sans son jeton."""

    id: int
    nom: str
    cree_le: datetime
    #  La dernière lecture — `None` tant qu'elle n'a rien lu.
    vu_le: datetime | None
    #  Sans lecture d'ici là, elle se retire seule (échéance glissante).
    expire_le: datetime


@router.post("", response_model=TelevisionConfirmee, status_code=201)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def appairer_television(
    request: Request,
    body: TelevisionDemandee,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """La personne saisit le code court affiché par sa TV, et la nomme. La TV lira ensuite
    ce que ce compte voit — la cloche, le Fil, la Communauté —, sans rien écrire. Un courriel le
    lui dit : si ce n'est pas elle, elle le saura."""
    maintenant = horloge.maintenant()
    if not place_pour_une_television(session, user.id, maintenant):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{TELEVISIONS_PAR_COMPTE} TV au plus — retirez-en une avant d'en appairer "
            "une autre.",
        )
    demande = present_ou_404(
        appairage_ecran.confirmer(
            session, body.code_court, body.nom.strip(), maintenant, utilisateur_id=user.id
        ),
        "Code inconnu ou expiré — affichez un nouveau code sur la TV.",
    )
    journaliser_securite(
        "television_appairee", acteur_id=user.id, cible_id=user.id, detail=f"demande {demande.id}"
    )
    nom = demande.nom or ""
    prevenir_de_l_appairage(session, user, nom, background_tasks)
    return TelevisionConfirmee(nom=nom)


@router.get("", response_model=list[TelevisionLue])
@limiter.limit(LIMITE_PREFERENCE)
def lister_televisions(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Les TV du compte, pour les voir et les retirer — jamais leur jeton."""
    return session.exec(
        select(Television)
        .where(Television.utilisateur_id == user.id)
        .order_by(Television.cree_le.desc(), Television.id.desc())
    ).all()


@router.delete("/{television_id}", status_code=204, response_class=Response)
@limiter.limit(LIMITE_PREFERENCE)
def retirer_television(
    request: Request,
    television_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Retire une TV de la personne : son jeton cesse aussitôt de servir."""
    session.delete(
        present_ou_404(
            appareil_du_compte(session, Television, television_id, user), "TV introuvable"
        )
    )
    session.commit()
    journaliser_securite(
        "television_retiree", acteur_id=user.id, cible_id=user.id, detail=f"tv {television_id}"
    )
    return Response(status_code=204)
