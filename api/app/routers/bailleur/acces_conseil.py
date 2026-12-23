"""Les badges du registre que le CONSEIL confie au locataire arrivant (#3934).

## Pourquoi (demandé le 23/12/2026)

Le conseil saisit le locataire qui vient d'emménager (`arrivants`) ; il lui remet
aussi le Vigik de l'appartement, la télécommande du parking — les vrais badges du
lot, ceux du registre. « Par défaut c'est le conseil, mais le copropriétaire est
seul maître de ces infos » :

- **Le conseil décide** tant que le lot n'a aucun copropriétaire inscrit
  (`appartenance.conseil_decide_des_acces`) ; il LIT ensuite, il n'écrit plus.
- **Les candidats sont les badges du LOT du bail** : un Vigik pour l'appartement, une
  télécommande pour le parking (l'import les pose sur ces lots), plus ceux que le bail a
  déjà reçus d'un autre lot. Le bailleur, lui, choisit parmi les badges de tous ses lots
  (`acces.acces_de`).
- **Qui fait quoi** : chaque remise et chaque retour s'écrit dans `remise_acces`, avec
  son auteur ; le copropriétaire inscrit ensuite le lit sur son bail.

La liste, la remise et le retour sont ceux du bailleur (`acces.lister_pour_le_bail`,
`remettre_les_choisis`, `rendre_les_choisis`), appelés avec d'autres candidats —
jamais recopiés.
"""

from typing import List

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from app.auth.appartenance import exiger_acces_du_conseil
from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import LocationBail, StatutBail, Utilisateur
from app.utils.acces_bail import confies
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404
from app.utils.types_acces import TYPES_ACCES

from .acces import (
    AccesDuBailOut,
    AccesOut,
    RemiseAccesOut,
    TransfertAccesIn,
    badges_par_bail,
    historique_du_bail,
    lister_pour_le_bail,
    remettre_les_choisis,
    rendre_les_choisis,
)

router = APIRouter()


def _badges_du_lot(session: Session, bail: LocationBail) -> dict[str, list]:
    """Les badges posés sur le lot du bail, et ceux que le bail a déjà reçus d'ailleurs —
    une télécommande d'un autre lot, remise par le copropriétaire (`acces_bail.confies`)."""
    candidats = {
        t.cle: {
            o.id: o
            for o in session.exec(select(t.modele).where(t.modele.lot_id == bail.lot_id)).all()
        }
        for t in TYPES_ACCES.values()
    }
    for cle, o in confies(session, bail.id):
        candidats[cle].setdefault(o.id, o)
    return {cle: list(par_id.values()) for cle, par_id in candidats.items()}


@router.get("/acces-des-baux-du-conseil", response_model=List[AccesDuBailOut])
def acces_des_baux_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : sous chaque bail en cours, les badges de son lot (#3955)."""
    baux = session.exec(select(LocationBail).where(LocationBail.statut != StatutBail.termine)).all()
    lots, ids = {b.lot_id for b in baux}, {b.id for b in baux}
    objets = {
        t.cle: session.exec(
            select(t.modele).where(t.modele.lot_id.in_(lots) | t.modele.bail_id.in_(ids))
        ).all()
        for t in TYPES_ACCES.values()
    }
    return badges_par_bail(session, baux, objets, langue=langue_de_la_requete(request))


@router.get("/arrivants/{bail_id}/acces", response_model=List[AccesOut])
def acces_du_lot(
    bail_id: int,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : les badges du lot du bail, et ce qui les rend transférables."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    return lister_pour_le_bail(
        session, bail, _badges_du_lot(session, bail), langue=langue_de_la_requete(request)
    )


@router.post("/arrivants/{bail_id}/remettre-acces", response_model=List[AccesOut])
def remettre_acces(
    bail_id: int,
    data: TransfertAccesIn,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : remettre des badges du lot au locataire — sans copropriétaire inscrit."""
    bail = exiger_acces_du_conseil(session, bail_id)
    candidats = _badges_du_lot(session, bail)
    return remettre_les_choisis(
        session, bail, data, candidats, user, langue=langue_de_la_requete(request)
    )


@router.post("/arrivants/{bail_id}/rendre-acces", response_model=List[AccesOut])
def rendre_acces(
    bail_id: int,
    data: TransfertAccesIn = TransfertAccesIn(),
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : les badges du bail reviennent au lot — sans copropriétaire inscrit."""
    bail = exiger_acces_du_conseil(session, bail_id)
    return rendre_les_choisis(
        session,
        bail,
        data,
        _badges_du_lot(session, bail),
        user,
        langue=langue_de_la_requete(request),
    )


@router.get("/arrivants/{bail_id}/acces/historique", response_model=List[RemiseAccesOut])
def historique_du_lot(
    bail_id: int,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Conseil / admin : qui a remis ou repris les badges de ce bail, et quand."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    return historique_du_bail(session, bail)
