"""Les lots du fichier au seul NOM DE FAMILLE d'un compte : proposés, jamais appliqués.

Un foyer partage ses lots, et le fichier du syndic n'en nomme souvent qu'une personne ; deux foyers
sans lien portent aussi le même nom. Rien dans le fichier ne les distingue : le conseil, lui, sait.
Il coche en validant le compte, ou plus tard sur la fiche de la personne. Le nom ET le prénom
rattachent seuls (`rapprochement_noms.nomme_la_personne`, `auto_match_service`).
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import LotImport, StatutUtilisateur, Utilisateur
from app.schemas_arrivee import LigneProposee
from app.utils.arrivee_declaree import COPRO
from app.utils.lignes_proposees import decrire, lignes_a_proposer, rattacher_les_lignes
from app.utils.nom_valide import cles_de, nom_de
from app.utils.rapprochement_noms import _matches_user, nomme_la_personne

#: À qui un lot du fichier peut revenir. Un locataire tient le sien de son bail, un aidant de
#: la personne qu'il aide.
CONCERNES = COPRO | {StatutUtilisateur.mandataire}


def lignes_du_nom(session: Session, compte: Utilisateur) -> list[LotImport]:
    """Les lignes qui portent son nom de famille, que ce compte n'a pas encore."""
    if compte.statut not in CONCERNES:
        return []
    cles = cles_de(compte)

    def porte_son_nom(cellule: str) -> bool:
        #  Avant la validation, qui rattache seule les lignes à son nom et son prénom, il n'y a
        #  rien à en dire.
        deja_dit = not compte.actif and nomme_la_personne(cellule, *nom_de(compte))
        return _matches_user(cellule, cles) and not deja_dit

    return lignes_a_proposer(session, compte, porte_son_nom)


def proposer(session: Session, compte: Utilisateur) -> list[LigneProposee]:
    """Ce que le conseil lit."""
    return decrire(lignes_du_nom(session, compte))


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
