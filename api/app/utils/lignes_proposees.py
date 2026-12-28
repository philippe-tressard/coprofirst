"""Des lignes du fichier des lots PROPOSÉES au conseil pour un compte, et rattachées s'il confirme.

Deux raisons de proposer : la société déclarée (`arrivee_societe`, #4130) et le nom de famille seul
(`lots_du_nom`). Chacune dit quelles lignes ; ce module dit lesquelles sont encore à proposer, et
porte le geste. Rien ne se rattache sans la confirmation du conseil.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.core import (
    LotImport,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
)
from app.schemas_arrivee import LigneProposee
from app.utils import horloge
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.resolution_lots import lot_de_import_ou_409
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import lecteur_des_perimees

_NATURES = {
    StatutUtilisateur.copropriétaire_bailleur: TypeLien.bailleur,
    StatutUtilisateur.mandataire: TypeLien.mandataire,
}


def _deja_rattachee(session: Session, ligne: LotImport, compte: Utilisateur) -> bool:
    lien = lien_compte_lot(session, compte.id, ligne.lot_id) if ligne.lot_id else None
    return bool(lien and lien.actif)


def lignes_a_proposer(
    session: Session, compte: Utilisateur, designe: Callable[[str], bool]
) -> list[LotImport]:
    """Les lignes dont `designe` reconnaît le nom, que ce compte n'a pas encore."""
    perimee = lecteur_des_perimees(session)
    lignes = session.exec(
        select(LotImport)
        .where(
            col(LotImport.nom_coproprietaire).is_not(None),
            LotImport.statut != StatutLotImport.ignore,
        )
        .order_by(col(LotImport.id))
    ).all()
    return [
        ligne
        for ligne in lignes
        if designe(ligne.nom_coproprietaire)
        and not perimee(ligne, compte)
        and not _deja_rattachee(session, ligne, compte)
    ]


def decrire(lignes: list[LotImport]) -> list[LigneProposee]:
    return [
        LigneProposee(
            import_id=ligne.id,
            nom_du_fichier=ligne.nom_coproprietaire or "",
            nom_du_lot=" ".join(filter(None, [ligne.type_raw, ligne.numero])),
        )
        for ligne in lignes
    ]


def _rattacher(session: Session, compte: Utilisateur, ligne: LotImport) -> int:
    """Ce lot est à ce compte, et à lui seul : le lien, et la ligne du fichier résolue sur lui.

    🔴 Personne d'autre n'est rattaché ici : le conseil ne confirme que ce compte. Si d'autres
    attendent sur la ligne, elle n'est pas dite résolue — l'appariement les jugera avec ses
    propres gardes (`resolution_lots._poser_liens`)."""
    nature = _NATURES.get(compte.statut, TypeLien.propriétaire)
    lot = lot_de_import_ou_409(session, ligne)
    lien = lien_compte_lot(session, compte.id, lot.id) or UserLot(user_id=compte.id, lot_id=lot.id)
    lien.type_lien, lien.actif = nature, True
    session.add(lien)
    occupants = [
        o for o in json.loads(ligne.utilisateurs_json or "[]") if o.get("user_id") != compte.id
    ]
    if occupants and ligne.statut != StatutLotImport.resolu:
        ligne.lot_id = lot.id
        session.add(ligne)
        return lot.id
    occupants.append({"user_id": compte.id, "type_lien": valeur(nature)})
    ligne.utilisateurs_json = json.dumps(occupants, ensure_ascii=False)
    ligne.lot_id, ligne.statut = lot.id, StatutLotImport.resolu
    ligne.resolu_le = horloge.maintenant()
    session.add(ligne)
    return lot.id


def rattacher_les_lignes(
    session: Session,
    compte: Utilisateur,
    import_ids: list[int],
    proposees: list[LotImport],
    refus: str,
) -> list[int]:
    """Le conseil confirme : ces lots sont ceux de ce compte. Rend les lots. Ne committe pas.
    `refus` : ce qu'on lui dit d'une ligne qui n'est plus proposée."""
    if not compte.actif:
        raise HTTPException(409, "Validez d'abord ce compte : ses lots se rattachent ensuite")
    par_id = {ligne.id: ligne for ligne in proposees}
    #  Rattachée entre-temps par le nom, à la validation : c'est fait, pas un refus.
    restantes = [
        import_id
        for import_id in dict.fromkeys(import_ids)
        if import_id in par_id
        or not (ligne := session.get(LotImport, import_id))
        or not _deja_rattachee(session, ligne, compte)
    ]
    if not set(restantes) <= par_id.keys():
        raise HTTPException(409, refus)
    lots = [_rattacher(session, compte, par_id[import_id]) for import_id in restantes]
    session.flush()
    adopter_baux_sans_bailleur(session)
    return lots


__all__ = ["decrire", "lignes_a_proposer", "rattacher_les_lignes"]
