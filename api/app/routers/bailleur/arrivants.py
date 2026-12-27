"""Le locataire arrivant que le CONSEIL enregistre sur un lot (#3778).

## Pourquoi (demandé le 20/12/2026)

Le conseil syndical apprend l'arrivée d'un locataire quand il doit changer le nom sur
la platine Vigik ; le propriétaire, lui, n'enregistre jamais son locataire. Le conseil
saisit donc le nouvel arrivant sur le lot — nom, prénom, coordonnées, date d'arrivée —,
qu'il ait un compte ou non, et que le propriétaire en ait un ou non.

- **Le bailleur** est le seul copropriétaire inscrit du lot, sinon personne
  (`utils/bailleur_du_lot`) ; il reprend le bail en se rattachant au lot.
- **Le remplacement** : saisir un arrivant sur un lot déjà loué termine le bail en
  cours à la date d'arrivée, dans la même transaction, et les badges que l'ancien locataire
  avait en main passent au nouveau (#3958, `utils/fin_de_bail`). Arrivée à venir (#4132) :
  l'ancien garde tout jusqu'à ce jour compris, et le nouveau attend. Le propriétaire ne terminait
  jamais le bail précédent, et `creer-multi` refusait (409).
- **L'inscription fait foi** : le compte qui répond au courriel saisi est rattaché tout
  de suite, et la saisie s'efface (`utils/locataire_du_bail`).
- **Rien n'est envoyé** à une personne sans compte : l'accueil de l'arrivant
  (`admin/arrivants`) part quand il s'inscrit, comme pour tout résident.

## Pourquoi des routes à part

Un bail sans bailleur a `bailleur_id` vide, et les apps publiées décodent les routes
de `baux` avec un entier obligatoire (`contrat/circulation`) : ces baux ne passent que
par ici, sous `BailArrivantOut`. Les gestes eux-mêmes — corriger, terminer — sont ceux
de `baux` et de `utils/fin_de_bail`, appelés, jamais recopiés.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import Field, model_validator
from sqlmodel import Session, select

from app.auth.adresse_compte import compte_par_adresse
from app.auth.appartenance import est_locataire_designable
from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.copropriete import Lot
from app.models.core import LocationBail, StatutBail, Utilisateur
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils import horloge
from app.utils.baux_en_cours import clause_en_attente
from app.utils.bailleur_du_lot import bailleur_du_lot
from app.utils.fin_de_bail import annuler_sortie, mettre_fin, remplacer
from app.utils.historique_bail import tracer_creation
from app.utils.journal_securite import journaliser_securite
from app.utils.limiter import LIMITE_RECHERCHE_DE_PERSONNES, limiter
from app.utils.locataire_du_bail import rattacher_compte
from app.utils.recuperer import ou_404
from app.utils.sortie_avis import prevenir

from .baux import exiger_locataire, modifier_bail
from .commun import BailArrivantOut, BailTerminer, BailUpdate, lire_baux

router = APIRouter()


class ArrivantCreate(CorpsRecu):
    """Le locataire qui vient d'emménager, tel que le conseil le saisit.

    Plusieurs lots : l'appartement, sa cave, son parking — un bail par lot, comme
    `creer-multi`.
    """

    lot_ids: List[int] = Field(min_length=1)
    #  Le nom, sauf si un compte est choisi : c'est alors lui qui le dit.
    locataire_nom: Optional[TexteCourt] = None
    locataire_prenom: Optional[TexteCourt] = None
    locataire_email: Optional[TexteCourt] = None
    locataire_telephone: Optional[TexteCourt] = None
    #  Le compte choisi par la recherche du formulaire de bail, s'il est déjà inscrit.
    locataire_id: Optional[int] = None
    #  Vide pour un locataire en place dont personne ne connaît l'arrivée (#3956).
    date_entree: Optional[date] = None
    date_sortie_prevue: Optional[date] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def _un_nom_ou_un_compte(self):
        if self.locataire_id is None and not (self.locataire_nom or "").strip():
            raise ValueError("Renseignez le nom du locataire, ou choisissez son compte")
        return self


def _compte_du_courriel(session: Session, courriel: Optional[str]) -> Optional[int]:
    """Le compte LOCATAIRE qui répond à ce courriel, s'il existe déjà — sinon `None`."""
    if not courriel:
        return None
    compte = compte_par_adresse(session, courriel)
    if compte is None or not est_locataire_designable(session, compte.id):
        return None
    return compte.id


def _a_remplacer(session: Session, lot: Lot) -> list[LocationBail]:
    """Les baux en cours de ce lot, que l'arrivant remplace — 409 si un autre y est déjà attendu.

    Le bail en attente n'a encore rien donné : on ne devine pas s'il est corrigé ou abandonné."""
    du_lot = (LocationBail.lot_id == lot.id, LocationBail.statut != StatutBail.termine)
    if session.exec(select(LocationBail.id).where(*du_lot, clause_en_attente())).first():
        raise HTTPException(
            status_code=409,
            detail=f"Un locataire est déjà attendu sur le lot {lot.numero} : "
            "corrigez son bail, ou supprimez-le",
        )
    return list(session.exec(select(LocationBail).where(*du_lot)).all())


@router.get("/baux-du-conseil", response_model=List[BailArrivantOut])
def baux_du_conseil(
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
):
    """Conseil / admin : TOUS les baux, ceux sans bailleur compris (tous statuts)."""
    baux = session.exec(select(LocationBail).order_by(LocationBail.cree_le.desc())).all()
    return lire_baux(session, baux, BailArrivantOut)


@router.post("/arrivants", response_model=List[BailArrivantOut], status_code=201)
@limiter.limit(LIMITE_RECHERCHE_DE_PERSONNES)
def enregistrer_arrivant(
    request: Request,
    data: ArrivantCreate,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    taches: BackgroundTasks = None,  # injectée par FastAPI
):
    """Le conseil enregistre le locataire arrivant de ces lots — et termine les baux qu'il remplace."""
    lots = [ou_404(session, Lot, lot_id, "Lot") for lot_id in dict.fromkeys(data.lot_ids)]
    #  Déjà inscrit — choisi, ou à ce courriel : son compte fait foi, la saisie s'efface.
    exiger_locataire(session, data.locataire_id)
    compte = data.locataire_id or _compte_du_courriel(session, data.locataire_email)
    maintenant = horloge.maintenant()
    crees: list[LocationBail] = []
    anciens = [ancien for lot in lots for ancien in _a_remplacer(session, lot)]
    for lot in lots:
        bail = LocationBail(
            lot_id=lot.id,
            bailleur_id=bailleur_du_lot(session, lot.id),
            locataire_nom=(data.locataire_nom or "").strip() or None,
            locataire_prenom=data.locataire_prenom,
            locataire_email=data.locataire_email,
            locataire_telephone=data.locataire_telephone,
            date_entree=data.date_entree,
            date_sortie_prevue=data.date_sortie_prevue,
            notes=data.notes,
            statut=StatutBail.actif,
            cree_le=maintenant,
            mis_a_jour_le=maintenant,
        )
        rattacher_compte(bail, compte)
        session.add(bail)
        crees.append(bail)
    session.flush()
    for bail in crees:
        tracer_creation(session, bail, user.id)
    prevenir(session, taches, remplacer(session, anciens, crees, data.date_entree, user))
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "arrivant_saisi",
        acteur_id=user.id,
        detail="baux " + ",".join(str(b.id) for b in crees),
    )
    session.commit()
    for bail in crees:
        session.refresh(bail)
    return lire_baux(session, crees, BailArrivantOut)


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
    modifier_bail(session, bail, data, user)
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]


@router.post("/arrivants/{bail_id}/terminer", response_model=BailArrivantOut)
def terminer_arrivant(
    bail_id: int,
    data: BailTerminer,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    taches: BackgroundTasks = None,  # injectée par FastAPI
):
    """Conseil / admin : terminer un bail, qu'il ait un bailleur ou non."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    prevenir(session, taches, mettre_fin(session, bail, data.date_sortie_reelle, user))
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]


@router.post("/arrivants/{bail_id}/annuler-sortie", response_model=BailArrivantOut)
def annuler_sortie_d_arrivant(
    bail_id: int,
    user: Utilisateur = Depends(require_cs_or_admin),
    session: Session = Depends(get_session),
    taches: BackgroundTasks = None,  # injectée par FastAPI
):
    """Conseil / admin : annuler une sortie enregistrée d'avance (#4132)."""
    bail = ou_404(session, LocationBail, bail_id, "Bail")
    prevenir(session, taches, annuler_sortie(session, bail, user))
    session.commit()
    session.refresh(bail)
    return lire_baux(session, [bail], BailArrivantOut)[0]
