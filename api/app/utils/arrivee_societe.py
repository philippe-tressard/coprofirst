"""La société déclarée par un copropriétaire, rapprochée du fichier des lots (#4130).

Le nom d'une société est public et seulement déclaré : la ligne qui le porte est PROPOSÉE au
conseil, avec le nom du fichier à côté, et rien ne se rattache sans qu'il la confirme. Changer
de société au profil ne rattache donc rien non plus. L'appariement automatique
(`auto_match_service`) ne lit que le nom et le prénom.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import LotImport, Utilisateur
from app.schemas_arrivee import ArriveeSaisie, LigneProposee
from app.utils.arrivee_declaree import COPRO, enregistrer, refuser_date_absurde
from app.utils.lignes_proposees import decrire, lignes_a_proposer, rattacher_les_lignes
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.societe_du_compte import changer_societe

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


def lignes_de_la_societe(session: Session, compte: Utilisateur) -> list[LotImport]:
    """Les lignes du fichier au nom de cette société, que ce compte n'a pas encore."""
    societe = _cle_de_nom(compte.societe)
    if set(societe.split()) <= _FORMES or compte.statut not in COPRO:
        return []
    #  En mots entiers : « SCI LOT » n'est pas « SCI LOTUS ».
    return lignes_a_proposer(session, compte, lambda nom: f" {societe} " in f" {_cle_de_nom(nom)} ")


def proposer(session: Session, compte: Utilisateur) -> list[LigneProposee]:
    return decrire(lignes_de_la_societe(session, compte))


def confirmer(session: Session, compte: Utilisateur, import_ids: list[int]) -> list[int]:
    """Le conseil confirme : ces lots sont ceux de ce compte. Rend les lots. Ne committe pas."""
    return rattacher_les_lignes(
        session,
        compte,
        import_ids,
        lignes_de_la_societe(session, compte),
        "Ces lots ne sont plus proposés pour cette société : relisez-les",
    )


__all__ = ["confirmer", "lignes_de_la_societe", "proposer", "recevoir"]
