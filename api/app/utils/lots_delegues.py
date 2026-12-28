"""Le lot qu'un aidant tient de la personne qu'il aide : il vaut ce que vaut la délégation.

À la validation de son compte, un aidant reçoit une copie du lien de la personne aidée
(`utils/aide_du_compte`). `UserLot.delegation_id` dit de quelle délégation elle vient, et la copie
s'éteint :

- quand la délégation prend fin, par un geste ou par sa date ;
- quand la personne aidée n'est plus elle-même rattachée au lot.

Elle devient SON lien, et y survit, dès que quelque chose le rattache pour lui-même : il achète le
lot, le conseil l'y rattache (`lots_rattaches.poser_titre`), le fichier du syndic le nomme, un bail
le loge.
"""

from __future__ import annotations

from sqlmodel import Session, col, select

from app.models.core import TypeLien, UserLot
from app.models.delegations import Delegation, StatutDelegation
from app.utils import horloge
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur, liberer_les_baux
from app.utils.lots_rattaches import (
    a_un_bail,
    lien_compte_lot,
    nomme_sur_le_lot,
    poser_titre,
)
from app.utils.mes_batiments import invalider_cache
from app.utils.rattachement_locataire import supprimer_lien


def _la_copie_tient(session: Session, copie: UserLot) -> bool:
    delegation = session.get(Delegation, copie.delegation_id)
    if delegation is None or delegation.statut not in (
        StatutDelegation.en_attente,
        StatutDelegation.active,
    ):
        return False
    if delegation.date_fin and delegation.date_fin < horloge.aujourd_hui():
        return False
    origine = lien_compte_lot(session, delegation.mandant_id, copie.lot_id)
    return bool(origine and origine.actif)


def eteindre(session: Session) -> int:
    """Défait les copies qui ne tiennent plus, et rend leur nombre. Ne committe pas.

    Toutes celles du site, et non celles d'un geste : elles se comptent sur les doigts, et ce qu'un
    geste a manqué se rattrape au suivant, ou à la purge du jour (`conservation_donnees`)."""
    session.flush()
    copies = session.exec(
        select(UserLot).where(col(UserLot.delegation_id).is_not(None), col(UserLot.actif).is_(True))
    ).all()
    eteintes = 0
    for copie in copies:
        if _la_copie_tient(session, copie):
            continue
        compte_id, lot_id = copie.user_id, copie.lot_id
        if nomme_sur_le_lot(session, compte_id, lot_id):
            poser_titre(copie, copie.type_lien)
        elif a_un_bail(session, compte_id, lot_id):
            poser_titre(copie, TypeLien.locataire)
        else:
            supprimer_lien(session, copie)
            liberer_les_baux(session, compte_id, lot_id)
            eteintes += 1
        invalider_cache(compte_id)
    if eteintes:
        adopter_baux_sans_bailleur(session)
        eteintes += eteindre(session)  # l'aidant d'un aidant
    return eteintes


__all__ = ["eteindre"]
