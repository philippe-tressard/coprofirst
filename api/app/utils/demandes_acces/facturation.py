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

from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import TypeLien, Utilisateur
from app.models.demandes_acces import EtapeDemandeAcces
from app.models.validations import CommandeAcces
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet
from app.utils import montants
from app.utils.batiment_du_lot import situation_du_lot
from app.utils.dates_fr import date_longue
from app.utils.demandes_acces import demandeurs, etapes
from app.utils.demandes_acces.reglages import Reglages
from app.utils.demandes_acces.stock import codes_pris
from app.utils.destinataires import formule_appel, interlocuteurs_syndic
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.noms import nom_affiche
from app.utils.proprietaires_du_lot import noms_des_bailleurs, noms_des_proprietaires
from app.utils.recuperer import ou_rien, precharger
from app.utils.types_acces import libelle_type_acces
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import est_nomme_en_entier
from app.utils.ventes import INACTIF, parties_de, ventes_en_vigueur

CODE_COURRIEL = "badge_facturation_syndic"


@dataclass(frozen=True)
class Payeur:
    """Le propriétaire à facturer. `nom` vide : personne ne le connaît."""

    nom: str
    #: Le bailleur du demandeur, s'il a un compte : il reçoit aussi le récap.
    bailleur: Optional[Utilisateur]
    #: Le demandeur loue ce lot : ce n'est pas lui qui paie.
    locataire: bool


def _vendeurs_depuis(session: Session, commande: CommandeAcces) -> Optional[list[Utilisateur]]:
    """Qui a vendu ce lot APRÈS que le badge y a été affecté ; `None` : il n'a pas été vendu."""
    affectee_le = session.exec(
        select(EtapeDemandeAcces.fait_le).where(
            EtapeDemandeAcces.commande_id == commande.id,
            EtapeDemandeAcces.etape == etapes.AFFECTATION,
        )
    ).first()
    if affectee_le is None:
        return None
    demandeur = ou_rien(session, Utilisateur, commande.user_id)
    ventes = [
        v
        for v in ventes_en_vigueur(session, commande.lot_id)
        if v.enregistree_le > affectee_le and not _achete_en_proprietaire(session, v, demandeur)
    ]
    if not ventes:
        return None
    vendeurs = {
        p.compte_id
        for p in parties_de(session, ventes[-1].id)  # la première depuis l'affectation
        if p.role == RoleVente.vendeur.value and p.compte_id
    }
    return precharger(session, Utilisateur, vendeurs)


def _achete_en_proprietaire(session: Session, vente: Vente, qui: Optional[Utilisateur]) -> bool:
    """Le demandeur est l'acheteur de cette vente, et il ne louait pas ce lot : le fichier des lots
    le donnait déjà pour propriétaire quand il a demandé ce badge (#4404). C'est lui qui paie, pas
    le vendeur. L'acheteur qui louait, lui, l'a demandé en locataire du vendeur."""
    if qui is None or not any(
        p.compte_id == qui.id
        if p.compte_id
        else est_nomme_en_entier(nom_affiche(p.prenom, p.nom), qui)
        for p in parties_de(session, vente.id)
        if p.role == RoleVente.acheteur.value
    ):
        return False
    locataire = TypeLien.locataire.value
    louait = select(VenteEffet.id).where(
        VenteEffet.vente_id == vente.id,
        VenteEffet.nature == NatureEffet.lien_acheteur.value,
        VenteEffet.compte_id == qui.id,
        col(VenteEffet.avant).in_([locataire, locataire + INACTIF]),
    )
    return session.exec(louait).first() is None


def _louait(session: Session, commande: CommandeAcces) -> bool:
    """Le demandeur a demandé ce badge en locataire, parti ou non depuis."""
    if commande.sans_compte:
        return False  # son bail l'a déjà dit (`demandeurs.loue`)
    lien = lien_compte_lot(session, commande.user_id, commande.lot_id)
    return bool(lien) and valeur(lien.type_lien) == TypeLien.locataire.value


def payeur(session: Session, commande: CommandeAcces) -> Payeur:
    """Qui paie : le propriétaire du lot. Le badge affecté, c'est celui de ce jour-là : ni une
    vente ni un départ survenus avant la facturation ne la font passer à un autre."""
    bail = ou_rien(session, LocationBail, commande.bail_id)
    locataire = bail is not None or demandeurs.loue(session, commande) or _louait(session, commande)
    if commande.sans_compte and not locataire:
        #  Le propriétaire qui l'a demandé, même s'il a vendu depuis.
        return Payeur(demandeurs.nom(session, commande), None, False)
    vendeurs = _vendeurs_depuis(session, commande)
    if vendeurs is not None:
        noms = sorted(nom_affiche(v.prenom, v.nom) for v in vendeurs)
        #  À plusieurs, rien ne dit lequel était le bailleur.
        return Payeur(
            ", ".join(noms), vendeurs[0] if locataire and len(vendeurs) == 1 else None, locataire
        )
    if bail is None and locataire:
        bail = demandeurs.bail_en_place(session, commande)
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
        "locataire": demandeurs.nom(session, commande) if qui.locataire else "",
    }


__all__ = [
    "CODE_COURRIEL",
    "Payeur",
    "contexte_facturation",
    "lieu_du_lot",
    "montant_propose",
    "payeur",
]
