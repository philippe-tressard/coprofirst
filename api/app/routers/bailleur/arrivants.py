"""Le locataire arrivant que le CONSEIL enregistre sur un lot (#3778).

## Pourquoi (demandé le 20/12/2026)

Le conseil syndical apprend l'arrivée d'un locataire quand il doit changer le nom sur
la platine Vigik ; le propriétaire, lui, n'enregistre jamais son locataire. Le conseil
saisit donc le nouvel arrivant sur le lot — nom, prénom, coordonnées, date d'arrivée —,
qu'il ait un compte ou non, et que le propriétaire en ait un ou non.

- **Le bailleur** est le seul copropriétaire inscrit du lot, sinon personne
  (`utils/bailleur_du_lot`) ; il reprend le bail en se rattachant au lot.
- **Le remplacement** : saisir un arrivant sur un lot déjà loué termine le bail en
  cours à la date d'arrivée — badges rendus —, dans la même transaction. Le
  propriétaire ne terminait jamais le bail précédent, et `creer-multi` refusait (409).
- **L'inscription fait foi** : le compte qui répond au courriel saisi est rattaché tout
  de suite, et la saisie s'efface (`utils/locataire_du_bail`).
- **Rien n'est envoyé** à une personne sans compte : l'accueil de l'arrivant
  (`admin/arrivants`) part quand il s'inscrit, comme pour tout résident.

## Pourquoi des routes à part

Un bail sans bailleur a `bailleur_id` vide, et les apps publiées décodent les routes
de `baux` avec un entier obligatoire (`contrat/circulation`) : ces baux ne passent que
par ici, sous `BailArrivantOut`. Les gestes eux-mêmes — corriger, terminer — sont ceux
de `baux` (`modifier_bail`, `terminer`), appelés, jamais recopiés.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth.adresse_compte import compte_par_adresse
from app.auth.appartenance import est_locataire_designable
from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Lot
from app.models.core import LocationBail, StatutBail, Utilisateur
from app.utils import horloge
from app.utils.acces_bail import adopter_declares
from app.utils.bailleur_du_lot import bailleur_du_lot
from app.utils.journal_securite import journaliser_securite
from app.utils.limiter import LIMITE_RECHERCHE_DE_PERSONNES, limiter
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.recuperer import ou_404

from .baux import exiger_locataire, modifier_bail, terminer
from .commun import BailArrivantOut, BailTerminer, BailUpdate, lire_baux

router = APIRouter()


class ArrivantCreate(BaseModel):
    """Le locataire qui vient d'emménager, tel que le conseil le saisit."""

    lot_id: int
    locataire_nom: str = Field(min_length=1)
    locataire_prenom: Optional[str] = None
    locataire_email: Optional[str] = None
    locataire_telephone: Optional[str] = None
    date_entree: date
    notes: Optional[str] = None


def _compte_du_courriel(session: Session, courriel: Optional[str]) -> Optional[int]:
    """Le compte LOCATAIRE qui répond à ce courriel, s'il existe déjà — sinon `None`."""
    if not courriel:
        return None
    compte = compte_par_adresse(session, courriel)
    if compte is None or not est_locataire_designable(session, compte.id):
        return None
    return compte.id


@router.get("/baux-du-conseil", response_model=List[BailArrivantOut])
def baux_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : TOUS les baux, ceux sans bailleur compris (tous statuts)."""
    baux = session.exec(select(LocationBail).order_by(LocationBail.cree_le.desc())).all()
    return lire_baux(session, baux, BailArrivantOut)


@router.post("/arrivants", response_model=BailArrivantOut, status_code=201)
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def enregistrer_arrivant(
    request: Request,
    data: ArrivantCreate,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Le conseil enregistre le locataire arrivant d'un lot — et termine le bail qu'il remplace."""
    lot = ou_404(session, Lot, data.lot_id, "Lot")
    for en_cours in session.exec(
        select(LocationBail).where(
            LocationBail.lot_id == lot.id,
            LocationBail.statut.in_([StatutBail.actif, StatutBail.en_cours_sortie]),  # type: ignore[attr-defined]
        )
    ).all():
        terminer(session, en_cours, data.date_entree)

    maintenant = horloge.maintenant()
    bail = LocationBail(
        lot_id=lot.id,
        bailleur_id=bailleur_du_lot(session, lot.id),
        locataire_nom=data.locataire_nom.strip(),
        locataire_prenom=data.locataire_prenom,
        locataire_email=data.locataire_email,
        locataire_telephone=data.locataire_telephone,
        date_entree=data.date_entree,
        notes=data.notes,
        statut=StatutBail.actif,
        cree_le=maintenant,
        mis_a_jour_le=maintenant,
    )
    #  Déjà inscrit à ce courriel : son compte fait foi, la saisie s'efface.
    rattacher_compte(bail, _compte_du_courriel(session, data.locataire_email))
    session.add(bail)
    session.flush()
    adopter_declares(session, bail)
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "arrivant_saisi", acteur_id=user.id, detail=f"lot {lot.id} · bail {bail.id}"
    )
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]


@router.patch("/arrivants/{bail_id}", response_model=BailArrivantOut)
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def corriger_arrivant(
    request: Request,
    bail_id: int,
    data: BailUpdate,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : corriger un bail, qu'il ait un bailleur ou non."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    exiger_locataire(session, data.locataire_id, deja=bail.locataire_id)
    modifier_bail(session, bail, data)
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]


@router.post("/arrivants/{bail_id}/terminer", response_model=BailArrivantOut)
def terminer_arrivant(
    bail_id: int,
    data: BailTerminer,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : terminer un bail, qu'il ait un bailleur ou non."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    terminer(session, bail, data.date_sortie_reelle)
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]
