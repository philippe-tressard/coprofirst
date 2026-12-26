"""La société d'un compte : la poser, la changer, et quand elle ne se vide pas (#4130).

Le fichier du syndic met parfois un lot au nom d'une SCI, dont le compte est celui du gérant.
Seule la société du compte les rapproche (`vente_depuis_fichier.est_nomme`) : vidée, le fichier
ne nommerait plus aucun copropriétaire du lot, et le lot passerait pour vendu (#4128). Elle se
remplace donc, sans se vider, tant qu'un lot rattaché à ce compte ne tient qu'à elle.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.core import LotImport, StatutUtilisateur, UserLot, Utilisateur
from app.utils.vente_depuis_fichier import est_nomme
from app.utils.vente_liens import COPROPRIETAIRES
from app.utils.ventes import Identite

#: Les profils qui ne s'inscrivent pas sans société ni fonction.
SOCIETE_EXIGEE = frozenset({StatutUtilisateur.syndic, StatutUtilisateur.mandataire})
SOCIETE_OBLIGATOIRE = (
    "Pour un profil syndic ou mandataire, la société et la fonction sont obligatoires."
)


def _un_lot_y_tient(session: Session, compte: Utilisateur) -> bool:
    lignes = session.exec(
        select(LotImport)
        .join(UserLot, col(UserLot.lot_id) == LotImport.lot_id)
        .where(
            UserLot.user_id == compte.id,
            UserLot.actif == True,  # noqa: E712
            col(UserLot.type_lien).in_(COPROPRIETAIRES),
            col(LotImport.nom_coproprietaire).is_not(None),
        )
    ).all()
    sans_elle = Identite(compte.nom, compte.prenom)
    return any(
        est_nomme(ligne.nom_coproprietaire, compte)
        and not est_nomme(ligne.nom_coproprietaire, sans_elle)
        for ligne in lignes
    )


def changer_societe(session: Session, compte: Utilisateur, societe: Optional[str]) -> None:
    """Remplace la société de ce compte ; vide, elle s'efface si rien n'y tient. Ne committe pas."""
    voulue = (societe or "").strip() or None
    if voulue is None and compte.societe:
        if compte.statut in SOCIETE_EXIGEE:
            raise HTTPException(400, SOCIETE_OBLIGATOIRE)
        if _un_lot_y_tient(session, compte):
            raise HTTPException(
                409, "Un lot est au nom de cette société : corrigez son nom, sans le vider"
            )
    compte.societe = voulue
    session.add(compte)


__all__ = ["SOCIETE_EXIGEE", "SOCIETE_OBLIGATOIRE", "changer_societe"]
