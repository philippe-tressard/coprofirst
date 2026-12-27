"""Remettre un badge du lot à une PERSONNE EXTÉRIEURE, ou le reprendre (#3777).

Deux gestes, pour le conseil (Espace CS › Badges & télécommandes) comme pour le
copropriétaire du lot (Mes lots & accès) : une seule paire de routes, et la règle qui
dit qui peut quoi vit dans `auth/appartenance.exiger_badge_a_remettre`. Les règles du
geste — lot exigé, exclusions, effacement — vivent dans `utils/acces_personne_exterieure`.

🔒 Rien de la personne ne part dans le journal du badge ni dans une cloche : un nom,
une fonction (« infirmière ») disent quelque chose du résident.
"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.auth.appartenance import exiger_badge_a_remettre
from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.acces.parc import type_acces_demande
from app.utils.acces_gestes import noter_modifie
from app.utils.acces_personne_exterieure import (
    PersonneExterieureBody,
    PersonneExterieureOut,
    remettre,
    reprendre,
)
from app.utils.types_acces import TypeAcces

router = APIRouter()


@router.put("/{type_cle}/{objet_id}/personne-exterieure", response_model=PersonneExterieureOut)
def remettre_a_une_personne_exterieure(
    objet_id: int,
    body: PersonneExterieureBody,
    user: Utilisateur = Depends(get_current_user),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """Remet le badge à cette personne — ou corrige la fiche de celle qui l'a en main."""
    objet = exiger_badge_a_remettre(session, type_acces, objet_id, user)
    personne = remettre(session, objet, body, user)
    noter_modifie(objet, user)
    session.add(objet)
    session.commit()
    session.refresh(personne)
    return PersonneExterieureOut.model_validate(personne, from_attributes=True)


@router.delete("/{type_cle}/{objet_id}/personne-exterieure", status_code=204)
def reprendre_a_la_personne_exterieure(
    objet_id: int,
    user: Utilisateur = Depends(get_current_user),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """La personne extérieure rend le badge : sa fiche s'efface. Sans personne, rien."""
    objet = exiger_badge_a_remettre(session, type_acces, objet_id, user)
    if reprendre(session, objet):
        noter_modifie(objet, user)
        session.add(objet)
        session.commit()
