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
from app.schemas_arrivee import ArriveeSaisie, LigneDeSociete
from app.utils import horloge
from app.utils.arrivee_declaree import COPRO, enregistrer, refuser_date_absurde
from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
from app.utils.lots_rattaches import lien_compte_lot
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.resolution_lots import lot_de_import_ou_409
from app.utils.societe_du_compte import changer_societe
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import lecteur_des_perimees


#: Ces mots seuls ne nomment aucune société : ils proposeraient toutes les lignes d'une SCI.
_FORMES = frozenset(
    {"sci", "sccv", "scpi", "sarl", "sas", "sasu", "eurl", "sa", "snc", "societe", "civile"}
    | {"immobiliere", "indivision"}
)


def recevoir(
    session: Session, compte: Utilisateur, saisie: ArriveeSaisie, *, par_le_conseil: bool = False
) -> bool:
    """Toutes les réponses d'un envoi : la société va au compte, le reste à la déclaration.
    Rend ce que rend `enregistrer`. Ne committe pas."""
    refuser_date_absurde(saisie)
    if saisie.societe is not None and compte.statut in COPRO:
        changer_societe(session, compte, saisie.societe)
    return enregistrer(session, compte, saisie, par_le_conseil=par_le_conseil)


def _deja_rattachee(session: Session, ligne: LotImport, compte: Utilisateur) -> bool:
    lien = lien_compte_lot(session, compte.id, ligne.lot_id) if ligne.lot_id else None
    return bool(lien and lien.actif)


def lignes_de_la_societe(session: Session, compte: Utilisateur) -> list[LotImport]:
    """Les lignes du fichier au nom de cette société, que ce compte n'a pas encore."""
    societe = _cle_de_nom(compte.societe)
    if set(societe.split()) <= _FORMES or compte.statut not in COPRO:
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


def _rattacher(session: Session, compte: Utilisateur, ligne: LotImport) -> int:
    """Ce lot est à ce compte, et à lui seul : le lien, et la ligne du fichier résolue sur lui.

    🔴 Personne d'autre n'est rattaché ici : le conseil ne confirme que ce compte. Si d'autres
    attendent sur la ligne, elle n'est pas dite résolue — l'appariement les jugera avec ses
    propres gardes (`resolution_lots._poser_liens`)."""
    nature = (
        TypeLien.bailleur
        if compte.statut == StatutUtilisateur.copropriétaire_bailleur
        else TypeLien.propriétaire
    )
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


def confirmer(session: Session, compte: Utilisateur, import_ids: list[int]) -> list[int]:
    """Le conseil confirme : ces lots sont ceux de ce compte. Rend les lots. Ne committe pas."""
    if not compte.actif:
        raise HTTPException(409, "Validez d'abord ce compte : ses lots se rattachent ensuite")
    proposees = {ligne.id: ligne for ligne in lignes_de_la_societe(session, compte)}
    #  Rattachée entre-temps par le nom, à la validation : c'est fait, pas un refus.
    restantes = [
        import_id
        for import_id in dict.fromkeys(import_ids)
        if import_id in proposees
        or not (ligne := session.get(LotImport, import_id))
        or not _deja_rattachee(session, ligne, compte)
    ]
    if not set(restantes) <= proposees.keys():
        raise HTTPException(409, "Ces lots ne sont plus proposés pour cette société : relisez-les")
    lots = [_rattacher(session, compte, proposees[import_id]) for import_id in restantes]
    session.flush()
    adopter_baux_sans_bailleur(session)
    return lots


__all__ = ["confirmer", "lignes_de_la_societe", "proposer", "recevoir"]
