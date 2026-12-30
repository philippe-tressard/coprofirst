"""Qui paie un badge, et le courriel qui le demande au syndic (#4370).

« C'est le syndic qui facture le propriétaire ; si la demande provient d'un locataire, le prévenir
que son bailleur sera facturé » (30/12/2026). Le conseil n'encaisse rien : il écrit au syndic. Le
demandeur — et son bailleur s'il est locataire — l'apprennent par leur récap (`recap`), qui dit le
montant et qui paie : un seul courriel par personne pour un même fait.

🔒 Aucun des deux commentaires n'y figure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.validations import CommandeAcces
from app.utils import montants
from app.utils.batiment_du_lot import situation_du_lot
from app.utils.baux_en_cours import clause_en_place
from app.utils.dates_fr import date_longue
from app.utils.demandes_acces import etapes
from app.utils.demandes_acces.reglages import Reglages
from app.utils.demandes_acces.stock import codes_pris
from app.utils.destinataires import formule_appel, interlocuteurs_syndic
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import loue_le_lot
from app.utils.noms import nom_affiche
from app.utils.proprietaires_du_lot import noms_des_bailleurs, noms_des_proprietaires
from app.utils.types_acces import libelle_type_acces

CODE_COURRIEL = "badge_facturation_syndic"


@dataclass(frozen=True)
class Payeur:
    """Le propriétaire à facturer. `nom` vide : personne ne le connaît."""

    nom: str
    #: Le bailleur du demandeur, s'il a un compte : il reçoit aussi le récap.
    bailleur: Optional[Utilisateur]
    #: Le demandeur loue ce lot : ce n'est pas lui qui paie.
    locataire: bool


def bail_du_demandeur(session: Session, commande: CommandeAcces) -> Optional[LocationBail]:
    return session.exec(
        select(LocationBail).where(
            LocationBail.lot_id == commande.lot_id,
            LocationBail.locataire_id == commande.user_id,
            clause_en_place(),
        )
    ).first()


def payeur(session: Session, commande: CommandeAcces) -> Payeur:
    locataire = loue_le_lot(session, commande.user_id, commande.lot_id)
    bail = bail_du_demandeur(session, commande) if locataire else None
    if bail is not None:
        bailleur = session.get(Utilisateur, bail.bailleur_id) if bail.bailleur_id else None
        return Payeur(noms_des_bailleurs(session, [bail])[bail.id], bailleur, True)
    nom = noms_des_proprietaires(session, [commande.lot_id])[commande.lot_id]
    return Payeur(nom, None, locataire)


def montant_propose(commande: CommandeAcces, reglages: Reglages) -> Optional[int]:
    """PURE. Le prix réglé fois la quantité ; `None` tant que le prix n'est pas saisi."""
    prix = reglages.prix.get(commande.type)
    return None if prix is None else prix * commande.quantite


def lieu_du_lot(session: Session, lot: Optional[Lot], langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« Logement 214 (lot 312), bât. 2 »."""
    if lot is None:
        return "?"
    situation = situation_du_lot(session, lot, langue)
    suite = f", {situation[:1].lower()}{situation[1:]}" if situation else ""
    return nom_du_lot(lot, langue) + suite


def contexte_facturation(session: Session, commande: CommandeAcces, montant_centimes: int) -> dict:
    """Le courriel de facturation. L'envoi et l'aperçu appellent CETTE fonction."""
    from app.utils.email.langue_envoi import figee, selon_langue

    qui = payeur(session, commande)
    demandeur = session.get(Utilisateur, commande.user_id)
    lot = session.get(Lot, commande.lot_id)
    return {
        "interlocuteurs": formule_appel(interlocuteurs_syndic(session)),
        "type": selon_langue(libelle_type_acces, commande.type),
        "quantite": commande.quantite,
        "codes": ", ".join(codes_pris(commande)),
        "remplacement": commande.raison in (etapes.PERTE, etapes.VOL),
        #  Une app publiée n'envoie pas de motif : le courriel n'en dit alors aucun.
        "supplementaire": commande.raison == etapes.SUPPLEMENTAIRE,
        "montant": montants.montant_fr(montants.en_euros(montant_centimes)),
        "proprietaire": qui.nom,
        "lot": figee(lambda langue: lieu_du_lot(session, lot, langue)),
        "date_remise": selon_langue(date_longue, commande.remis_le) if commande.remis_le else "",
        "locataire": nom_affiche(demandeur.prenom, demandeur.nom)
        if qui.locataire and demandeur
        else "",
    }


__all__ = [
    "CODE_COURRIEL",
    "Payeur",
    "bail_du_demandeur",
    "contexte_facturation",
    "lieu_du_lot",
    "montant_propose",
    "payeur",
]
