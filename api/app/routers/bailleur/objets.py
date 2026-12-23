"""L'inventaire d'un bail — ce qui a été remis au locataire, et ce qu'il rend.

## Ce que ces cinq routes gouvernent

Une remise (`POST`), une correction (`PATCH`), un retour ou une perte
(`POST …/retour`), une suppression, et la lecture.

🔴 **Le retour a son propre geste, et ce n'est pas un caprice** : il pose le
statut ET la date ensemble. `ObjetUpdate` ne les expose donc pas — les ouvrir
donnerait deux chemins vers le même fait, dont un capable d'écrire « rendu »
sans date.

⚠️ Jusqu'au 06/09/2026, `POST …/objets` n'était appelé par AUCUN écran, et
`BailCreateMulti` ne porte pas d'objets : il était donc impossible d'enregistrer
quoi que ce soit dans cet inventaire. L'écran manquait, pas le serveur (#806).
"""

from app.utils import horloge
from typing import List

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.auth.deps import require_proprietaire
from app.database import get_session
from app.models.bailleur import LocationBail, NatureGeste
from app.models.core import (
    RemiseObjet,
    StatutObjet,
    Utilisateur,
)

from .commun import ObjetCreate, ObjetOut, ObjetUpdate, RetourObjet
from app.auth.appartenance import exiger_bail_du_bailleur
from app.utils.historique_bail import changement, differences, etat, tracer
from app.utils.recuperer import ou_404
from app.utils.acces_bail import objets_remis

router = APIRouter()


def _designation(objet: RemiseObjet) -> str:
    """« Clé porte palière × 2 » — ce que l'historique garde de l'objet, même supprimé."""
    return f"{objet.libelle} × {objet.quantite}" if objet.quantite != 1 else objet.libelle


def _bail_et_objet(
    session: Session, bail_id: int, obj_id: int, user: Utilisateur
) -> tuple[LocationBail, RemiseObjet]:
    """Le bail de ce bailleur (403 sinon), et l'objet de SON inventaire (404 sinon)."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    return bail, ou_404(session, RemiseObjet, obj_id, "Objet", sous={"bail_id": bail_id})


# ── Routes objets ─────────────────────────────────────────────────────────────


@router.get("/baux/{bail_id}/objets", response_model=List[ObjetOut])
def list_objets(
    bail_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    exiger_bail_du_bailleur(session, bail_id, user)
    objets = objets_remis(session, bail_id)
    return objets


@router.post("/baux/{bail_id}/objets", response_model=ObjetOut, status_code=201)
def ajouter_objet(
    bail_id: int,
    data: ObjetCreate,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    objet = RemiseObjet(
        bail_id=bail_id,
        type=data.type,
        libelle=data.libelle,
        quantite=data.quantite,
        reference=data.reference,
        statut=StatutObjet.en_possession,
        remis_le=data.remis_le,
        notes=data.notes,
        cree_le=horloge.maintenant(),
    )
    session.add(objet)
    remis = [changement("remis_le", None, objet.remis_le)] if objet.remis_le else []
    tracer(session, bail, NatureGeste.objet_remis, user.id, remis, _designation(objet))
    session.commit()
    session.refresh(objet)
    return objet


@router.patch("/baux/{bail_id}/objets/{obj_id}", response_model=ObjetOut)
def update_objet(
    bail_id: int,
    obj_id: int,
    data: ObjetUpdate,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail, objet = _bail_et_objet(session, bail_id, obj_id, user)
    avant, nom = etat(objet), _designation(objet)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(objet, k, v)
    if dits := differences(avant, etat(objet)):
        tracer(session, bail, NatureGeste.objet_corrige, user.id, dits, nom)
    session.add(objet)
    session.commit()
    session.refresh(objet)
    return objet


@router.post("/baux/{bail_id}/objets/{obj_id}/retour", response_model=ObjetOut)
def retour_objet(
    bail_id: int,
    obj_id: int,
    data: RetourObjet,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail, objet = _bail_et_objet(session, bail_id, obj_id, user)
    objet.statut = StatutObjet.perdu if data.perdu else StatutObjet.rendu
    objet.rendu_le = data.rendu_le or horloge.aujourd_hui()
    geste = NatureGeste.objet_perdu if data.perdu else NatureGeste.objet_rendu
    rendu = [changement("rendu_le", None, objet.rendu_le)]
    tracer(session, bail, geste, user.id, rendu, _designation(objet))
    session.add(objet)
    session.commit()
    session.refresh(objet)
    return objet


@router.delete("/baux/{bail_id}/objets/{obj_id}", status_code=204)
def supprimer_objet(
    bail_id: int,
    obj_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
):
    bail, objet = _bail_et_objet(session, bail_id, obj_id, user)
    tracer(session, bail, NatureGeste.objet_supprime, user.id, objet=_designation(objet))
    session.delete(objet)
    session.commit()
