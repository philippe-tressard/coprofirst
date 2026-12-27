"""Une ligne d'import de lot corrigée ou résolue : qui elle rattache, et qui elle détache (#4176).

Une ligne RÉSOLUE a déjà posé des liens. La corriger les fait suivre :

| Le geste | Ce qui suit |
|---|---|
| une personne retirée de la ligne | son lien à ce lot se défait |
| un autre lot | elle rattache au nouveau, et défait les liens à l'ancien |
| le lot délié | les liens se défont, et la ligne revient en attente : rien ne la relirait « résolue » sans lot |
| un autre titre pour une personne rattachée | son lien prend ce titre, et ses badges suivent |
| une personne ajoutée | elle est rattachée, fût-elle déjà partie : c'est un choix |

Quitter un lot ne défait que ce que la ligne y tenait seule : le lien d'une vente, d'un bail en place
ou d'une autre ligne y reste, avec ses badges (`_a_une_autre_origine`). Une arrivée déclarée n'en est
pas une : elle ne donne aucun droit et ne nomme le lot qu'en texte libre.

L'écran renvoie TOUS les occupants, même pour changer la seule note : un compte que la ligne nommait
déjà garde sa situation, lien éteint ou absent compris, et la liste le montre.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.core import Lot, LotImport, StatutLotImport, TypeLien, UserLot
from app.utils.acces_bail import baux_en_cours_du_locataire
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur, liberer_les_baux
from app.utils.lots_delegues import eteindre
from app.utils.lots_rattaches import (
    a_quitte_le_lot,
    lien_compte_lot,
    occupants_de,
    poser_titre,
    titre_sur_la_ligne,
)
from app.utils.rattachement_locataire import lier_locataire, supprimer_lien
from app.utils.recuperer import ou_404
from app.utils.valeurs import valeur
from app.utils.ventes import tenu_d_une_vente


def encore_au_lot(session: Session, occupants: list[dict], lot_id: int) -> list[dict]:
    """Les occupants de la ligne, sans ceux qui ont déjà quitté ce lot."""
    qui = [titre_sur_la_ligne(o) for o in occupants]
    return [
        o
        for o, (user_id, titre) in zip(occupants, qui)
        if not a_quitte_le_lot(session, user_id, lot_id, titre)
    ]


def comptes_nommes(occupants: list[dict]) -> set[int]:
    return {o["user_id"] for o in occupants if o.get("user_id")}


def lier_les_occupants(
    session: Session, occupants: list[dict], lot_id: int, *, choisis: bool = False
) -> None:
    """Crée le lien de chaque compte nommé qui n'en a pas encore sur ce lot.

    Un lien déjà présent n'est jamais dupliqué ; éteint, il ne se rétablit que pour une personne
    que le conseil vient de choisir (`choisis`).
    """
    for uid, titre in map(titre_sur_la_ligne, occupants):
        if not uid:
            continue
        if titre == TypeLien.locataire:
            #  Le lien ET les badges du lot : la seule porte (#2267).
            lier_locataire(session, uid, [ou_404(session, Lot, lot_id, "Lot")])
            continue
        existant = lien_compte_lot(session, uid, lot_id)
        if not existant:
            session.add(UserLot(user_id=uid, lot_id=lot_id, type_lien=titre, actif=True))
        elif choisis and not existant.actif:
            poser_titre(existant, titre)
            session.add(existant)


def _nomme_par_une_autre(session: Session, imp: LotImport, uid: int, lot_id: int) -> bool:
    autres = select(LotImport).where(
        LotImport.lot_id == lot_id,
        LotImport.id != imp.id,
        LotImport.statut == StatutLotImport.resolu,
    )
    return any(uid in comptes_nommes(occupants_de(ligne)) for ligne in session.exec(autres).all())


def _a_une_autre_origine(session: Session, imp: LotImport, lien: UserLot) -> bool:
    """Ce lien à un lot que la ligne quitte ne vient pas d'elle seule : il y reste."""
    if valeur(lien.type_lien) == TypeLien.locataire.value and any(
        bail.lot_id == lien.lot_id for bail in baux_en_cours_du_locataire(session, lien.user_id)
    ):
        return True
    return tenu_d_une_vente(session, lien) or _nomme_par_une_autre(
        session, imp, lien.user_id, lien.lot_id
    )


def _changer_les_titres(
    session: Session, imp: LotImport, avant: list[dict], occupants: list[dict], acteur_id: int
) -> None:
    """Le titre que ce geste change, pour qui est encore rattaché — jamais pour un parti."""
    titres_d_avant = {titre_sur_la_ligne(o) for o in avant}
    for occupant in occupants:
        uid, titre = titre_sur_la_ligne(occupant)
        if (uid, titre) in titres_d_avant or uid not in comptes_nommes(avant):
            continue
        lien = lien_compte_lot(session, uid, imp.lot_id)
        if lien and lien.actif and valeur(lien.type_lien) != titre.value:
            #  Défait puis refait : un locataire rend ses badges, un nouveau locataire les reçoit.
            supprimer_lien(session, lien)
            session.flush()
            lier_les_occupants(session, [occupant], imp.lot_id)
            liberer_les_baux(session, uid, imp.lot_id, acteur_id)


def suivre_la_correction(
    session: Session,
    imp: LotImport,
    lot_avant: int | None,
    avant: list[dict],
    choisis: set[tuple[int, TypeLien]],
    acteur_id: int,
) -> None:
    """Les liens suivent la ligne RÉSOLUE qui vient d'être corrigée — le tableau du module —, et
    les baux en cours suivent les liens.

    `avant` : ses occupants d'avant ; `choisis` : ceux que ce geste ajoute. Ne committe pas.
    """
    _changer_les_liens(session, imp, lot_avant, avant, choisis, acteur_id)
    session.flush()
    eteindre(session)  # un aidant tient son lot de la personne qui vient de perdre le sien
    adopter_baux_sans_bailleur(session)


def _changer_les_liens(
    session: Session,
    imp: LotImport,
    lot_avant: int | None,
    avant: list[dict],
    choisis: set[tuple[int, TypeLien]],
    acteur_id: int,
) -> None:
    occupants, autre_lot = occupants_de(imp), imp.lot_id != lot_avant
    restent = comptes_nommes(occupants)
    for uid in sorted(comptes_nommes(avant)) if lot_avant else ():
        if uid in restent and not autre_lot:
            continue
        lien = lien_compte_lot(session, uid, lot_avant)
        #  Éteint, il n'ouvre rien et garde la trace du départ, que l'annulation d'une vente relit.
        if not lien or not lien.actif:
            continue
        #  Retirée de la ligne sur le même lot, c'est un choix : son lien se défait toujours.
        if not (autre_lot and _a_une_autre_origine(session, imp, lien)):
            supprimer_lien(session, lien)
            liberer_les_baux(session, uid, lot_avant, acteur_id)
    if not imp.lot_id:
        imp.statut, imp.resolu_le = StatutLotImport.en_attente, None
        return
    if autre_lot:
        #  Sur un autre lot, la ligne se résout comme une neuve.
        lier_les_occupants(session, encore_au_lot(session, occupants, imp.lot_id), imp.lot_id)
    else:
        _changer_les_titres(session, imp, avant, occupants, acteur_id)
    ajoutes = [o for o in occupants if titre_sur_la_ligne(o) in choisis]
    lier_les_occupants(session, ajoutes, imp.lot_id, choisis=True)


__all__ = ["comptes_nommes", "encore_au_lot", "lier_les_occupants", "suivre_la_correction"]
