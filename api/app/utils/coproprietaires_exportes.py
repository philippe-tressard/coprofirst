"""Le copropriétaire de chaque lot, écrit comme les fichiers d'import l'attendent (#4030).

Trois exports au format d'import nomment un copropriétaire : les lots, les Vigik, les
télécommandes. Un seul calcul, et ce n'est pas qu'une question de copie : l'import des
télécommandes retrouve son lot en cherchant ce nom dans le fichier des LOTS
(`lot_des_imports`). Deux écritures d'un même nom, et la télécommande perdrait son lot.

## Le fichier d'origine, ou les comptes ?

| Ce que l'application sait | Ce qui s'écrit |
|---|---|
| le fichier nomme chaque compte copropriétaire du lot | le nom du fichier : il porte souvent un conjoint sans compte |
| … et un compte qu'il ne nomme pas | le nom du fichier, puis ce compte |
| aucun compte du lot n'est au fichier (une vente) | les comptes seuls, sans le n° de copropriétaire de l'ancien |
| pas de compte | le nom du fichier |
| nom du fichier effacé (deux ans, `conservation_donnees`) | les comptes, ou rien |

« NOM Prénom », séparés par « ; » : l'ordre du syndic, dont le rapprochement lit la famille
en premier mot. Un mandataire de gestion n'est pas copropriétaire : il ne s'écrit pas.
"""

from __future__ import annotations

from collections import defaultdict
from typing import NamedTuple, Optional

from sqlmodel import Session, select

from app.models.core import LotImport, TypeLien, UserLot, Utilisateur
from app.utils.lot_des_imports import imports_situes
from app.utils.noms import cle_de_classement
from app.utils.rapprochement_noms import _cle_de_nom, _matches_user, _user_keys

#: Un mandataire porte les badges du lot, il n'en est pas le copropriétaire.
_COPROPRIETAIRES = (TypeLien.propriétaire, TypeLien.bailleur)

SEPARATEUR_NOMS = " ; "


class CoproprietaireExporte(NamedTuple):
    nom: Optional[str] = None
    numero: Optional[str] = None


def nom_ecrit(nom: Optional[str], prenom: Optional[str]) -> str:
    """« DUPONT Jean » : l'ordre et la casse du fichier du syndic."""
    return " ".join(p for p in ((nom or "").strip().upper(), (prenom or "").strip()) if p)


def nom_de_fichier(compte: Utilisateur) -> str:
    return nom_ecrit(compte.nom, compte.prenom)


def _est_nomme(nom_du_fichier: str, compte: Utilisateur) -> bool:
    if _matches_user(nom_du_fichier, _user_keys(compte.nom, compte.prenom)):
        return True
    #  Une SCI au fichier, son gérant pour compte : c'est le même copropriétaire.
    societe = _cle_de_nom(compte.societe)
    return bool(societe) and societe in _cle_de_nom(nom_du_fichier)


def lignes_situees(session: Session) -> dict[int, LotImport]:
    """`{lot: sa ligne du fichier des lots}` — la première qui porte un nom, sinon la première."""
    lignes: dict[int, LotImport] = {}
    for ligne in sorted(imports_situes(session), key=lambda li: li.id):
        gardee = lignes.get(ligne.lot_id)
        if gardee is None or (ligne.nom_coproprietaire and not gardee.nom_coproprietaire):
            lignes[ligne.lot_id] = ligne
    return lignes


def coproprietaires_par_lot(
    session: Session, lignes: dict[int, LotImport]
) -> dict[int, CoproprietaireExporte]:
    """`{lot: son copropriétaire, tel qu'un fichier d'import le nomme}` — la table du module.

    `lignes` : `lignes_situees`. Un lot absent du résultat n'a pas de copropriétaire connu.
    """
    comptes: dict[int, list[Utilisateur]] = defaultdict(list)
    for lot_id, compte in session.exec(
        select(UserLot.lot_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(UserLot.actif == True, UserLot.type_lien.in_(_COPROPRIETAIRES))  # noqa: E712
    ).all():
        comptes[lot_id].append(compte)

    sortie: dict[int, CoproprietaireExporte] = {}
    for lot_id in {*comptes, *lignes}:
        ligne = lignes.get(lot_id)
        au_fichier = (ligne.nom_coproprietaire if ligne else None) or None
        numero = ligne.no_coproprietaire if ligne else None
        du_lot = sorted(comptes.get(lot_id, []), key=lambda u: cle_de_classement(u.prenom, u.nom))
        noms = [au_fichier] if au_fichier else []
        absents = [u for u in du_lot if not au_fichier or not _est_nomme(au_fichier, u)]
        if au_fichier and du_lot and len(absents) == len(du_lot):
            noms, numero = [], None
        noms += dict.fromkeys(nom_de_fichier(u) for u in absents)
        sortie[lot_id] = CoproprietaireExporte(SEPARATEUR_NOMS.join(noms) or None, numero)
    return sortie


__all__ = [
    "CoproprietaireExporte",
    "SEPARATEUR_NOMS",
    "coproprietaires_par_lot",
    "lignes_situees",
    "nom_de_fichier",
]
