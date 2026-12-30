"""Les lots d'un compte : ceux qu'un lien ACTIF lui rattache, et rien d'autre.

## 🔴 Pourquoi aucun repli « tous les lots »

`GET /lots/mes-lots` rendait jusqu'au 16/10/2026 TOUS les lots de la résidence
à un administrateur, un conseiller ou un opérateur sans lot propre — « pour
consulter le patrimoine ». Les écrans, eux, y lisent « mes lots » : le profil
proposait l'étage de trente logements à un compte qui n'en habite aucun,
l'accueil lui attribuait l'étage du premier appartement venu, et les accès lui
offraient de commander un badge pour des lots où la commande est refusée
(`est_rattache_au_lot`). Consulter tout le patrimoine a sa route,
`GET /lots/admin/tous`, réservée au conseil et à l'administration.

La même requête était écrite ici ET dans `utils/alerte_etage` — qui, elle,
refusait le repli : deux écritures d'une notion divergent sur le cas limite.
"""

from __future__ import annotations

import json

from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.core import Lot, LotImport, TypeLien, UserLot
from app.utils.baux_en_cours import clause_en_place
from app.utils.valeurs import valeur


def type_lien_de(texte: str | None) -> TypeLien:
    """La nature d'un lien lue dans un fichier d'import, sans casse ni espace — propriétaire si
    elle n'en est pas une. Écrite deux fois avant #3435 (l'import des lots, l'appariement)."""
    try:
        return TypeLien((texte or "").strip().lower())
    except ValueError:
        return TypeLien.propriétaire


def lien_compte_lot(session: Session, user_id: int, lot_id: int) -> UserLot | None:
    """Le lien de ce compte à ce lot, actif ou non — `None` s'il n'y en a pas (#3432)."""
    return session.exec(
        select(UserLot).where(UserLot.user_id == user_id, UserLot.lot_id == lot_id)
    ).first()


def poser_titre(lien: UserLot, type_lien: TypeLien) -> None:
    """Ce lot est à ce compte, à ce titre et pour lui-même : un lien copié pour l'aidant d'un
    copropriétaire (`lots_delegues`) devient le sien."""
    lien.type_lien, lien.actif, lien.delegation_id = type_lien, True, None


def est_au_lot(
    session: Session, user_id: int | None, lot_id: int | None, titre: TypeLien = TypeLien.locataire
) -> bool:
    """Ce compte est à ce lot aujourd'hui : un lien actif ou, comme locataire, un bail en place —
    le créer ne rallume pas le lien."""
    if not user_id or not lot_id:
        return False
    lien = lien_compte_lot(session, user_id, lot_id)
    if lien and lien.actif:
        return True
    return titre == TypeLien.locataire and a_un_bail(session, user_id, lot_id)


def a_un_bail(session: Session, user_id: int, lot_id: int) -> bool:
    bail = select(LocationBail.id).where(
        LocationBail.locataire_id == user_id, LocationBail.lot_id == lot_id, clause_en_place()
    )
    return session.exec(bail).first() is not None


def loue_le_lot(session: Session, user_id: int | None, lot_id: int | None) -> bool:
    """Ce compte est LOCATAIRE de ce lot aujourd'hui — celui qui l'a acheté ne l'est plus."""
    if not user_id or not lot_id:
        return False
    lien = lien_compte_lot(session, user_id, lot_id)
    locataire = lien and lien.actif and valeur(lien.type_lien) == TypeLien.locataire.value
    return bool(locataire) or a_un_bail(session, user_id, lot_id)


def a_quitte_le_lot(
    session: Session, user_id: int | None, lot_id: int | None, titre: TypeLien = TypeLien.locataire
) -> bool:
    """Ce compte a été rattaché à ce lot et n'y est plus. Jamais rattaché, il ne l'a pas quitté."""
    if not user_id or not lot_id or lien_compte_lot(session, user_id, lot_id) is None:
        return False
    return not est_au_lot(session, user_id, lot_id, titre)


def occupants_de(ligne: LotImport) -> list[dict]:
    """Les occupants qu'une ligne de l'import des lots nomme — aucun si le JSON est illisible."""
    try:
        occupants = json.loads(ligne.utilisateurs_json or "[]")
    except (ValueError, TypeError):
        return []
    return [o for o in occupants if isinstance(o, dict)] if isinstance(occupants, list) else []


def titre_sur_la_ligne(occupant: dict) -> tuple[int | None, TypeLien]:
    """Qui une ligne d'import nomme, et à quel titre — la seule lecture d'un occupant."""
    return occupant.get("user_id"), type_lien_de(occupant.get("type_lien"))


def nomme_sur_le_lot(session: Session, user_id: int, lot_id: int) -> bool:
    """Une ligne d'import de ce lot nomme-t-elle ce compte ?"""
    lignes = session.exec(select(LotImport).where(LotImport.lot_id == lot_id)).all()
    return any(titre_sur_la_ligne(o)[0] == user_id for ligne in lignes for o in occupants_de(ligne))


def retirer_des_lignes(session: Session, user_id: int, lot_id: int, *, locataire=False) -> None:
    """Ce compte n'est plus à ce lot : les lignes d'import du lot cessent de le nommer, sans quoi
    la prochaine résolution le rattacherait. `locataire` : à ce seul titre. Ne committe pas."""
    for ligne in session.exec(select(LotImport).where(LotImport.lot_id == lot_id)).all():
        occupants = occupants_de(ligne)
        titres = [titre_sur_la_ligne(o) for o in occupants]
        restants = [
            o
            for o, (uid, titre) in zip(occupants, titres)
            if uid != user_id or (locataire and titre != TypeLien.locataire)
        ]
        if len(restants) != len(occupants):
            ligne.utilisateurs_json = json.dumps(restants, ensure_ascii=False)
            session.add(ligne)


def liens_actifs_de(session: Session, user_id: int) -> list[UserLot]:
    """Les liens actifs de ce compte, quel que soit le lot (#3432)."""
    return list(
        session.exec(
            select(UserLot).where(UserLot.user_id == user_id, UserLot.actif == True)  # noqa: E712
        ).all()
    )


def rattachements_du_compte(session: Session, user_id: int) -> list[tuple[Lot, UserLot]]:
    """Chaque lot rattaché à ce compte par un lien actif, avec ce lien — un lot une fois,
    rangés par lot.

    Par IDENTIFIANT (#3428) : quatre modules qui n'avaient que `user_id` avaient
    réécrit la jointure sans tri ni dédoublonnage. `uq_user_lot` tient un lien par
    compte et par lot (#4368), sauf sur une base qui portait déjà des doublons
    (migration 0450) : c'est pour elle que la lecture dédoublonne encore.
    """
    lignes = session.exec(
        select(Lot, UserLot)
        .join(UserLot, UserLot.lot_id == Lot.id)
        .where(UserLot.user_id == user_id, UserLot.actif == True)  # noqa: E712
        .order_by(Lot.id)
    ).all()
    par_lot: dict[int, tuple[Lot, UserLot]] = {}
    for lot, lien in lignes:
        par_lot.setdefault(lot.id, (lot, lien))
    return list(par_lot.values())


def lots_du_compte(session: Session, user_id: int) -> list[Lot]:
    """Les lots activement rattachés à ce compte — vide s'il n'en a aucun, quel que soit son rôle."""
    return [lot for lot, _ in rattachements_du_compte(session, user_id)]
