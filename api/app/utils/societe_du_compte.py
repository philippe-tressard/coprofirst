"""La société d'un compte : la poser, la changer, et quand elle ne se vide pas (#4130).

Le fichier du syndic met parfois un lot au nom d'une SCI, dont le compte est celui du gérant.
Seule la société du compte les rapproche (`vente_depuis_fichier.est_nomme`) : vidée, le fichier
ne nommerait plus aucun copropriétaire du lot, et le lot passerait pour vendu (#4128). Elle ne se
vide donc pas quand une ligne deviendrait périmée — la question se pose à la règle elle-même,
avec et sans la société. La remplacer reste permis : corriger son nom est le droit de chacun.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.core import LotImport, StatutLotImport, StatutUtilisateur, UserLot, Utilisateur
from app.utils.vente_depuis_fichier import lecteur_des_perimees
from app.utils.vente_liens import COPROPRIETAIRES

#: Les profils qui ne s'inscrivent pas sans société ni fonction.
SOCIETE_EXIGEE = frozenset({StatutUtilisateur.syndic, StatutUtilisateur.mandataire})
SOCIETE_OBLIGATOIRE = (
    "Pour un profil syndic ou mandataire, la société et la fonction sont obligatoires."
)


def _lignes_qui_valent(session: Session, compte: Utilisateur) -> set[int]:
    """Les lignes du fichier, sur les lots de ce compte, que rien ne dément."""
    lignes = session.exec(
        select(LotImport)
        .join(UserLot, col(UserLot.lot_id) == LotImport.lot_id)
        .where(
            UserLot.user_id == compte.id,
            UserLot.actif == True,  # noqa: E712
            col(UserLot.type_lien).in_(COPROPRIETAIRES),
            LotImport.statut != StatutLotImport.ignore,
        )
    ).all()
    perimee = lecteur_des_perimees(session)
    #  Jugées comme résolues : un fichier récent est cru tant qu'il attend, et ne le serait plus
    #  à la prochaine résolution, une fois la société partie.
    resolues = [LotImport(**{**li.model_dump(), "statut": StatutLotImport.resolu}) for li in lignes]
    return {ligne.id for ligne in resolues if not perimee(ligne)}


def changer_societe(session: Session, compte: Utilisateur, societe: Optional[str]) -> None:
    """Remplace la société de ce compte ; vide, elle s'efface si aucun lot n'y tient.
    Ne committe pas."""
    voulue = (societe or "").strip()
    #  Le profil la renvoie à chaque enregistrement : la même ne change rien, même « - ».
    if voulue == (compte.societe or "").strip():
        return
    #  « - » n'est pas un nom : c'est une société qu'on vide. Un autre alphabet en est un.
    voulue = voulue if any(c.isalnum() for c in voulue) else None
    if voulue is None and compte.societe:
        if compte.statut in SOCIETE_EXIGEE:
            raise HTTPException(400, SOCIETE_OBLIGATOIRE)
        avant, actuelle = _lignes_qui_valent(session, compte), compte.societe
        compte.societe = None
        if avant - _lignes_qui_valent(session, compte):
            compte.societe = actuelle
            raise HTTPException(
                409, "Un lot est au nom de cette société : corrigez son nom, sans le vider"
            )
    compte.societe = voulue
    session.add(compte)


__all__ = ["SOCIETE_EXIGEE", "SOCIETE_OBLIGATOIRE", "changer_societe"]
