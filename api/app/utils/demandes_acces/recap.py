"""Le récap de fin : ce que la personne a en main, le badge neuf surligné (#4370).

« En final envoyer un récap au demandeur (et copropriétaire) en surlignant l'élément acheté »
(30/12/2026). Il part à la clôture, au demandeur et à son bailleur s'il est locataire ; il tient
lieu de copie de la facturation, dont il dit le montant et le payeur.

🔒 Chacun y lit SES badges (`badges.tableau`), jamais ceux de l'autre.
"""

from __future__ import annotations

from typing import Optional

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.auth.adresse_compte import normaliser_adresse
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.validations import CommandeAcces
from app.utils import montants
from app.utils.dates_fr import date_longue
from app.utils.demandes_acces import badges, facturation
from app.utils.demandes_acces.stock import codes_pris
from app.utils.email.langue_envoi import figee, selon_langue
from app.utils.noms import nom_affiche
from app.utils.types_acces import libelle_type_acces

CODE_COURRIEL = "badge_recap"


def destinataires(session: Session, commande: CommandeAcces) -> list[Utilisateur]:
    """Le demandeur, puis son bailleur : ceux qui ont une adresse, une fois chacun."""
    demandeur = session.get(Utilisateur, commande.user_id)
    vus: dict[str, Utilisateur] = {}
    for compte in (demandeur, facturation.payeur(session, commande).bailleur):
        if adresse := normaliser_adresse(compte.email if compte else None):
            vus.setdefault(adresse, compte)
    return list(vus.values())


def contexte_recap(
    session: Session, commande: CommandeAcces, compte: Utilisateur, montant: Optional[int]
) -> dict:
    """Le récap de `compte`. L'envoi et l'aperçu appellent CETTE fonction."""
    qui = facturation.payeur(session, commande)
    demandeur = session.get(Utilisateur, commande.user_id)
    lot = session.get(Lot, commande.lot_id)
    codes = codes_pris(commande)
    au_bailleur = compte.id != commande.user_id
    return {
        "destinataire": {"prenom": compte.prenom, "nom": compte.nom},
        "type": selon_langue(libelle_type_acces, commande.type),
        "codes": ", ".join(codes),
        "lot": figee(lambda langue: facturation.lieu_du_lot(session, lot, langue)),
        "date_remise": selon_langue(date_longue, commande.remis_le) if commande.remis_le else "",
        "locataire": nom_affiche(demandeur.prenom, demandeur.nom)
        if au_bailleur and demandeur
        else "",
        "montant": montants.montant_fr(montants.en_euros(montant)) if montant is not None else "",
        #  Vide : c'est la personne qui lit que le syndic facture.
        "bailleur": (qui.nom or "?") if qui.locataire and not au_bailleur else "",
        "badges": badges.tableau(session, compte, {(commande.type, code) for code in codes}),
    }


def envoyer(session: Session, commande: CommandeAcces, taches: BackgroundTasks) -> None:
    """Après la clôture : le dossier est déjà terminé, un récap qui ne part pas ne le rouvre pas."""
    from app.utils.email import send_email

    for compte in destinataires(session, commande):
        ctx = contexte_recap(session, commande, compte, commande.montant_centimes)
        taches.add_task(
            send_email,
            code="badge_recap",
            to=compte.email,
            context=ctx,
            destinataire_id=compte.id,
        )


__all__ = ["CODE_COURRIEL", "contexte_recap", "destinataires", "envoyer"]
