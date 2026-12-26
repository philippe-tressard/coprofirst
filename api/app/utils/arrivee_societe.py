"""La société déclarée par un copropriétaire, rapprochée du fichier des lots (#4130).

Le nom d'une société est public et seulement déclaré : la ligne qui le porte est PROPOSÉE au
conseil, avec le nom du fichier à côté, et rien ne se rattache sans qu'il la confirme. Changer
de société au profil ne rattache donc rien non plus. L'appariement automatique
(`auto_match_service`) ne lit que le nom et le prénom.
"""

from __future__ import annotations

import json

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
from app.schemas_arrivee import LigneDeSociete
from app.utils import horloge
from app.utils.arrivee_declaree import COPRO
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.resolution_lots import PlaceAmbigue, lot_de_import
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import lecteur_des_perimees


def _deja_rattachee(session: Session, ligne: LotImport, compte: Utilisateur) -> bool:
    lien = lien_compte_lot(session, compte.id, ligne.lot_id) if ligne.lot_id else None
    return bool(lien and lien.actif)


def lignes_de_la_societe(session: Session, compte: Utilisateur) -> list[LotImport]:
    """Les lignes du fichier au nom de cette société, que ce compte n'a pas encore."""
    societe = _cle_de_nom(compte.societe)
    if not societe or compte.statut not in COPRO:
        return []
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
        #  En mots entiers : « SCI LOT » n'est pas « SCI LOTUS ».
        if f" {societe} " in f" {_cle_de_nom(ligne.nom_coproprietaire)} "
        and not perimee(ligne, compte)
        and not _deja_rattachee(session, ligne, compte)
    ]


def proposer(session: Session, compte: Utilisateur) -> list[LigneDeSociete]:
    return [
        LigneDeSociete(
            import_id=ligne.id,
            nom_du_fichier=ligne.nom_coproprietaire or "",
            nom_du_lot=" ".join(filter(None, [ligne.type_raw, ligne.numero])),
        )
        for ligne in lignes_de_la_societe(session, compte)
    ]


def confirmer(session: Session, compte: Utilisateur, import_ids: list[int]) -> list[int]:
    """Le conseil confirme : ces lots sont ceux de ce compte. Rend les lots. Ne committe pas."""
    if not compte.actif:
        raise HTTPException(409, "Validez d'abord ce compte : ses lots se rattachent ensuite")
    proposees = {ligne.id: ligne for ligne in lignes_de_la_societe(session, compte)}
    if not set(import_ids) <= proposees.keys():
        raise HTTPException(409, "Ces lots ne sont plus proposés pour cette société : relisez-les")
    nature = (
        TypeLien.bailleur
        if compte.statut == StatutUtilisateur.copropriétaire_bailleur
        else TypeLien.propriétaire
    )
    lots = []
    for import_id in dict.fromkeys(import_ids):
        ligne = proposees[import_id]
        try:
            lot = lot_de_import(session, ligne)
        except PlaceAmbigue as exc:
            raise HTTPException(
                409, "Plusieurs places portent ce numéro : choisissez le lot d'abord"
            ) from exc
        lien = lien_compte_lot(session, compte.id, lot.id)
        lien = lien or UserLot(user_id=compte.id, lot_id=lot.id)
        lien.type_lien, lien.actif = nature, True
        session.add(lien)
        occupants = [
            o for o in json.loads(ligne.utilisateurs_json or "[]") if o.get("user_id") != compte.id
        ]
        occupants.append({"user_id": compte.id, "type_lien": valeur(nature)})
        ligne.utilisateurs_json = json.dumps(occupants, ensure_ascii=False)
        ligne.lot_id, ligne.statut = lot.id, StatutLotImport.resolu
        ligne.resolu_le = horloge.maintenant()
        session.add(ligne)
        lots.append(lot.id)
    session.flush()
    return lots


__all__ = ["confirmer", "lignes_de_la_societe", "proposer"]
