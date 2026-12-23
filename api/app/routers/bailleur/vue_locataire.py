"""Ce qu'un locataire lit de son propre bail, et des badges qui lui ont été confiés.

Le pendant de `acces`, côté bailleur ; sorti de ce module par le plafond de modularité.
"""

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, computed_field
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import Batiment, Lot, StatutBail, Utilisateur
from app.utils import noms
from app.utils.acces_bail import baux_en_cours_du_locataire, confies
from app.utils.batiments import libelle_batiment_ou
from app.utils.entree_bail import entree_servie
from app.utils.etages import etage_label
from app.utils.langue import langue_de_la_requete
from app.utils.lecture import lire_objet
from app.utils.libelles_lot import libelle_type_complet, nom_du_lot
from app.utils.valeurs import valeur

from .acces import AccesOut, _sortie

router = APIRouter()


@router.get("/mes-acces-recus", response_model=List[AccesOut])
def mes_acces_recus(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : voir les Vigik/TC qui lui ont été confiés par son bailleur."""
    langue = langue_de_la_requete(request)
    baux = baux_en_cours_du_locataire(session, user.id)
    return [
        _sortie(session, {}, cle, o, langue=langue)
        for b in baux
        for cle, o in confies(session, b.id)
    ]


# ── Vue locataire : son bail actif ────────────────────────────────────────────


class BailLocataireOut(BaseModel):
    id: int
    lot_id: int
    lot_numero: Optional[str] = None
    #: Le lot tel qu'il se nomme partout — « Logement 321 (lot 312) » (`nom_du_lot`, #3975).
    lot_nom: Optional[str] = None
    lot_type: Optional[str] = None
    lot_type_appartement: Optional[str] = None
    #: Le type du lot et sa précision en clair — « Appartement – T3 » (#2507).
    lot_libelle_type_complet: Optional[str] = None
    lot_etage: Optional[int] = None
    #: L'étage en clair — « RDC », « 2ème », « SS 1 » ; vide sans étage (#2633).
    lot_etage_libelle: str = ""
    lot_superficie: Optional[float] = None
    lot_batiment_nom: Optional[str] = None
    bailleur_nom: str
    bailleur_prenom: str
    bailleur_email: Optional[str]
    bailleur_telephone: Optional[str]
    date_entree: date
    #: Faux : personne ne connaît la date ; `date_entree` est le jour de la saisie (#3956).
    date_entree_connue: bool = True
    date_sortie_prevue: Optional[date]
    statut: StatutBail
    acces: List[AccesOut] = []

    class Config:
        from_attributes = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bailleur_nom_affiche(self) -> str:
        """« Prénom NOM » du bailleur (`utils/noms.nom_affiche`), servi au locataire (#2633)."""
        return noms.nom_affiche(self.bailleur_prenom, self.bailleur_nom)


@router.get("/mon-bail", response_model=Optional[BailLocataireOut])
def mon_bail(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire inscrit : voir son bail actif et les accès confiés par le bailleur."""
    langue = langue_de_la_requete(request)
    bail = next(iter(baux_en_cours_du_locataire(session, user.id)), None)
    if not bail:
        return None
    #  Un bail sans bailleur inscrit (#3778) : les champs du bailleur restent vides.
    bailleur = session.get(Utilisateur, bail.bailleur_id) if bail.bailleur_id else None
    bail_lot = session.get(Lot, bail.lot_id)
    bail_bat = (
        session.get(Batiment, bail_lot.batiment_id) if (bail_lot and bail_lot.batiment_id) else None
    )
    acces_list = [
        _sortie(session, {}, cle, o, langue=langue) for cle, o in confies(session, bail.id)
    ]
    return lire_objet(
        BailLocataireOut,
        bail,
        lot_numero=bail_lot.numero if bail_lot else None,
        lot_nom=nom_du_lot(bail_lot, langue) if bail_lot else None,
        lot_type=valeur(bail_lot.type) if bail_lot else None,
        lot_type_appartement=bail_lot.type_appartement if bail_lot else None,
        lot_libelle_type_complet=(
            libelle_type_complet(bail_lot.type, bail_lot.type_appartement, langue)
            if bail_lot
            else None
        ),
        lot_etage=bail_lot.etage if bail_lot else None,
        lot_etage_libelle=etage_label(bail_lot.etage, langue=langue) if bail_lot else "",
        lot_superficie=bail_lot.superficie if bail_lot else None,
        #  🔴 `bail_bat.nom` jusqu'au 02/10/2026 (#1563) : `Batiment` n'a pas de
        #  `nom`, et la route levait dès que le lot du bail avait un bâtiment —
        #  le locataire lisait « Impossible de charger votre bail ».
        lot_batiment_nom=libelle_batiment_ou(bail_bat, None, langue=langue),
        **entree_servie(bail),
        bailleur_nom=bailleur.nom if bailleur else "",
        bailleur_prenom=bailleur.prenom if bailleur else "",
        bailleur_email=bailleur.email if bailleur else None,
        bailleur_telephone=bailleur.telephone if bailleur else None,
        acces=acces_list,
    )
