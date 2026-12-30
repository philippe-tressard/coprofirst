"""Ce que le demandeur suit de ses demandes de badge, et ce qu'elles coûteront (#4370).

« Mes demandes » revient dans « Mes lots & accès » : où en est la demande, comment le badge a été
remis, et son commentaire. Celui du conseil n'y figure jamais.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, NaiveDatetime
from sqlmodel import Session

from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.validations import CommandeAcces, StatutCommande
from app.utils import messages_api
from app.utils.demandes_acces import etapes, stock
from app.utils.demandes_acces.creation import prix_annonces
from app.utils.demandes_acces.etapes import Faites
from app.utils.demandes_acces.gestes import phrase_de_remise
from app.utils.demandes_acces.schemas import ConditionsCommande, Raison
from app.utils.lecture import lire_objet
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import loue_le_lot
from app.utils.recuperer import precharger
from app.utils.types_acces import libelle_type_acces

Suivi = Literal["recue", "en_preparation", "remise", "terminee", "refusee"]

LIBELLES_SUIVI: dict[str, str] = {
    "recue": "Reçue",
    "en_preparation": "En préparation",
    "remise": "Remis",
    "terminee": "Terminée",
    "refusee": "Refusée",
}


class CommandeSuivie(BaseModel):
    """Une de mes demandes. Les huit premiers champs sont ceux que les apps publiées lisent."""

    id: int
    user_id: int
    lot_id: int
    type: str
    quantite: int
    #: Mon commentaire, que le conseil lit.
    motif: Optional[str] = None
    statut: str
    cree_le: NaiveDatetime
    raison: Optional[Raison] = None
    type_libelle: str
    lot: str
    suivi: Suivi
    suivi_libelle: str
    codes: list[str]
    remis_le: Optional[date] = None
    #: « Dans votre boîte aux lettres le 30/12/2026, par … » — vide tant que rien n'est remis.
    remise: str = ""
    motif_refus: Optional[str] = None
    #: Le conseil me demande de relire la liste de mes badges.
    a_verifier: bool = False
    #: Le conseil l'a enregistrée en mon nom.
    saisie_par_conseil: bool = False


def _suivi(commande: CommandeAcces, deja: Faites) -> Suivi:
    if commande.statut == StatutCommande.refusee:
        return "refusee"
    if etapes.REMISE in deja:
        return "remise"
    if commande.statut == StatutCommande.acceptee:
        return "terminee"
    return "en_preparation" if etapes.STOCK in deja else "recue"


def suivre(session: Session, commandes: list[CommandeAcces], langue: str) -> list[CommandeSuivie]:
    faites = etapes.faites(session, [c.id for c in commandes])
    lots = {lot.id: lot for lot in precharger(session, Lot, {c.lot_id for c in commandes})}
    #  Gardés le temps de la lecture : la session ne retient ses lignes que faiblement.
    _remettants = precharger(session, Utilisateur, {c.remis_par_id for c in commandes})
    sortie = []
    for commande in commandes:
        deja = faites[commande.id]
        suivi = _suivi(commande, deja)
        lot = lots.get(commande.lot_id)
        sortie.append(
            lire_objet(
                CommandeSuivie,
                commande,
                type_libelle=libelle_type_acces(commande.type, langue),
                lot=nom_du_lot(lot, langue) if lot else "?",
                suivi=suivi,
                suivi_libelle=messages_api.texte(LIBELLES_SUIVI[suivi], langue),
                codes=stock.codes_pris(commande) if etapes.affectee(deja) else [],
                remise=phrase_de_remise(session, commande, langue),
                a_verifier=commande.statut == StatutCommande.en_attente
                and etapes.LISTE_ENVOYEE in deja
                and etapes.LISTE_VERIFIEE not in deja,
                saisie_par_conseil=etapes.SAISIE in deja,
            )
        )
    return sortie


def conditions(session: Session, user_id: int, lot_id: int) -> ConditionsCommande:
    return ConditionsCommande(
        prix=prix_annonces(session),
        facture_au_bailleur=loue_le_lot(session, user_id, lot_id),
    )


__all__ = ["CommandeSuivie", "conditions", "suivre"]
