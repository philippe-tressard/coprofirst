"""Les lots du fichier que le nom ne suffit pas à attribuer : proposés, jamais appliqués.

« Le conseil confirme » (Philippe, 27/12/2026). Deux cas : le fichier ne porte que son nom de
famille, ou une personne d'un autre foyer a le même nom et le même prénom (`utils/homonymes`).
Un foyer partage ses lots, et le fichier du syndic n'en nomme souvent qu'une personne ; deux foyers
sans lien portent aussi le même nom. Rien dans le fichier ne les distingue : le conseil, lui, sait.
Il coche en validant le compte, ou plus tard sur la fiche de la personne. Le nom ET le prénom,
quand aucun autre foyer ne les porte, rattachent seuls (`rapprochement_noms.nomme_la_personne`,
`auto_match_service`).
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import LotImport, StatutUtilisateur, Utilisateur
from app.schemas_arrivee import LotsDuNom
from app.utils import homonymes
from app.utils.arrivee_declaree import COPRO
from app.utils.lignes_proposees import decrire, lignes_a_proposer, rattacher_les_lignes
from app.utils.rapprochement_noms import _matches_user, _user_keys, nomme_la_personne

#: À qui un lot du fichier peut revenir. Un locataire tient le sien de son bail, un aidant de
#: la personne qu'il aide.
CONCERNES = COPRO | {StatutUtilisateur.mandataire}


def lignes_du_nom(session: Session, compte: Utilisateur) -> list[LotImport]:
    """Les lignes qui portent son nom de famille, que ce compte n'a pas encore."""
    if compte.statut not in CONCERNES:
        return []
    cles = _user_keys(compte.nom, compte.prenom)
    seul_de_son_nom = not homonymes.a_un_homonyme(session, compte)

    def porte_son_nom(cellule: str) -> bool:
        #  Avant la validation, qui rattache seule les lignes à son nom et son prénom, il n'y a
        #  rien à en dire.
        deja_dit = (
            not compte.actif
            and seul_de_son_nom
            and nomme_la_personne(cellule, compte.nom, compte.prenom)
        )
        return _matches_user(cellule, cles) and not deja_dit

    return lignes_a_proposer(session, compte, porte_son_nom)


def proposer(session: Session, compte: Utilisateur, langue: str) -> LotsDuNom:
    """Ce que le conseil lit : les lots, et qui d'autre porte ce nom."""
    lignes = decrire(lignes_du_nom(session, compte))
    porteurs = homonymes.decrire(session, compte, langue) if lignes else []
    return LotsDuNom(lignes=lignes, porteurs=porteurs)


def confirmer(session: Session, compte: Utilisateur, import_ids: list[int]) -> dict:
    """Le conseil confirme : ces lots sont ceux de ce compte, et leurs badges suivent, comme au
    rattachement automatique. Rend les lots et le compte des badges. Ne committe pas."""
    from app.utils.auto_match_service import _auto_match_tc, _auto_match_vigik

    lots = rattacher_les_lignes(
        session,
        compte,
        import_ids,
        lignes_du_nom(session, compte),
        "Ces lots ne sont plus proposés pour ce nom : relisez-les",
    )
    if not lots:
        return {"lots": [], "tc": 0, "vigik": 0}
    return {
        "lots": lots,
        "tc": _auto_match_tc(compte, session),
        "vigik": _auto_match_vigik(compte, session),
    }


__all__ = ["CONCERNES", "confirmer", "lignes_du_nom", "proposer"]
