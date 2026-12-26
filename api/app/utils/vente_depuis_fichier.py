"""Le nom qu'une ligne du fichier des lots porte vaut-il ENCORE ? (#4128)

Après une vente, la ligne d'import du lot garde le nom que portait l'ancien fichier du
syndic. L'export le savait (#4030), les autres lecteurs non : le nom périmé rattachait encore
un compte, un locataire ou une télécommande à un lot vendu — donc ses badges et ses documents.

## La règle, écrite une fois

Une ligne est **périmée** quand son lot a des comptes copropriétaires et qu'elle n'en nomme
AUCUN. Un seul compte nommé suffit à la garder : le conjoint cité sans compte reste reconnu.

| Ce que l'application sait du lot | La ligne |
|---|---|
| pas de compte copropriétaire | vaut |
| un compte au moins y est nommé (nom, nom composé, société) | vaut |
| aucun ne l'est | périmée |
| … mais elle attend encore, importée après la création de tous ces comptes | vaut : le fichier est le plus récent des deux, et nomme peut-être l'acquéreur |

⚠️ Un nom d'usage sans rien de commun avec le fichier se lit comme une vente : rien, dans les
données, ne les distingue. Le doute se règle dans le sens sûr — l'appariement automatique
s'abstient, le conseil rattache à la main —, et aucun lien existant n'est touché.

🔒 `tests/test_vente_depuis_fichier.py` : la règle, chaque lecteur, et le refus d'un module qui
lirait le nom sans elle.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Callable, Optional

from sqlmodel import Session, select

from app.models.core import LotImport, StatutLotImport, TypeLien, UserLot, Utilisateur
from app.utils.comptes import est_compte_technique
from app.utils.rapprochement_noms import _cle_de_nom, _matches_user, _user_keys

#: Un mandataire porte les badges du lot, il n'en est pas le copropriétaire.
_COPROPRIETAIRES = (TypeLien.propriétaire, TypeLien.bailleur)


def est_nomme(nom_du_fichier: Optional[str], compte: Utilisateur) -> bool:
    """Le fichier nomme-t-il ce compte ?"""
    if _matches_user(nom_du_fichier or "", _user_keys(compte.nom, compte.prenom)):
        return True
    #  Une SCI au fichier, son gérant pour compte : c'est le même copropriétaire.
    societe = _cle_de_nom(compte.societe)
    return bool(societe) and societe in _cle_de_nom(nom_du_fichier)


def comptes_coproprietaires(session: Session) -> dict[int, list[Utilisateur]]:
    """`{lot: ses comptes copropriétaires}`, lus une fois pour tous les lots."""
    comptes: dict[int, list[Utilisateur]] = defaultdict(list)
    for lot_id, compte in session.exec(
        select(UserLot.lot_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(UserLot.actif == True, UserLot.type_lien.in_(_COPROPRIETAIRES))  # noqa: E712
    ).all():
        comptes[lot_id].append(compte)
    return comptes


def est_perimee(ligne: LotImport, comptes: list[Utilisateur]) -> bool:
    """La règle du module — `comptes` : les copropriétaires inscrits du lot de cette ligne."""
    #  Un compte technique n'habite pas la résidence : il n'a rien acheté.
    acquereurs = [c for c in comptes if not est_compte_technique(c)]
    if not ligne.nom_coproprietaire or not acquereurs:
        return False
    if any(est_nomme(ligne.nom_coproprietaire, c) for c in acquereurs):
        return False
    fichier_plus_recent = (
        ligne.statut != StatutLotImport.resolu
        and ligne.importe_le is not None
        and all(c.cree_le < ligne.importe_le for c in acquereurs)
    )
    return not fichier_plus_recent


def lecteur_des_perimees(session: Session) -> Callable[[LotImport], bool]:
    """`périmée(ligne)`, pour qui en juge plusieurs : les comptes sont lus une seule fois."""
    comptes = comptes_coproprietaires(session)

    def perimee(ligne: LotImport) -> bool:
        return est_perimee(ligne, comptes.get(ligne.lot_id, []))

    return perimee


__all__ = ["comptes_coproprietaires", "est_nomme", "est_perimee", "lecteur_des_perimees"]
