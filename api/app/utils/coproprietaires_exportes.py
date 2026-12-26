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
| le nom du fichier est périmé (une vente, `vente_depuis_fichier`) | les comptes seuls, sans le n° de copropriétaire de l'ancien |
| pas de compte | le nom du fichier |
| nom du fichier effacé (deux ans, `conservation_donnees`) | les comptes, ou rien |

« NOM Prénom », séparés par « ; » : l'ordre du syndic, dont le rapprochement lit la famille
en premier mot. Un mandataire de gestion n'est pas copropriétaire : il ne s'écrit pas.
"""

from __future__ import annotations

from typing import NamedTuple, Optional

from sqlmodel import Session

from app.models.core import LotImport, Utilisateur
from app.utils.lot_des_imports import imports_situes
from app.utils.noms import cle_de_classement
from app.utils.vente_depuis_fichier import (
    comptes_coproprietaires,
    est_nomme,
    lecteur_des_perimees,
)

SEPARATEUR_NOMS = " ; "


class CoproprietaireExporte(NamedTuple):
    nom: Optional[str] = None
    numero: Optional[str] = None


def nom_ecrit(nom: Optional[str], prenom: Optional[str]) -> str:
    """« DUPONT Jean » : l'ordre et la casse du fichier du syndic."""
    return " ".join(p for p in ((nom or "").strip().upper(), (prenom or "").strip()) if p)


def nom_de_fichier(compte: Utilisateur) -> str:
    return nom_ecrit(compte.nom, compte.prenom)


def noms_de_fichier(comptes: list[Utilisateur]) -> list[str]:
    """Ces comptes, nommés et rangés comme un fichier les écrit — un homonyme une fois."""
    ranges = sorted(comptes, key=lambda u: cle_de_classement(u.prenom, u.nom))
    return list(dict.fromkeys(nom_de_fichier(u) for u in ranges))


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
    comptes, perimee = comptes_coproprietaires(session), lecteur_des_perimees(session)
    sortie: dict[int, CoproprietaireExporte] = {}
    for lot_id in {*comptes, *lignes}:
        ligne = lignes.get(lot_id)
        au_fichier = (ligne.nom_coproprietaire if ligne else None) or None
        numero = ligne.no_coproprietaire if ligne else None
        du_lot = comptes.get(lot_id, [])
        noms = [au_fichier] if au_fichier else []
        absents = [u for u in du_lot if not au_fichier or not est_nomme(au_fichier, u)]
        if ligne and perimee(ligne):
            noms, numero = [], None
        noms += noms_de_fichier(absents)
        sortie[lot_id] = CoproprietaireExporte(SEPARATEUR_NOMS.join(noms) or None, numero)
    return sortie


def coproprietaires_des_lots_vendus(session: Session) -> dict[int, str]:
    """`{lot: ses copropriétaires actuels}`, pour les seuls lots vendus depuis le fichier."""
    perimee = lecteur_des_perimees(session)
    vendus = {lot_id: li for lot_id, li in lignes_situees(session).items() if perimee(li)}
    actuels = coproprietaires_par_lot(session, vendus)
    return {lot_id: actuels[lot_id].nom for lot_id in vendus}


__all__ = [
    "CoproprietaireExporte",
    "SEPARATEUR_NOMS",
    "coproprietaires_des_lots_vendus",
    "coproprietaires_par_lot",
    "lignes_situees",
    "nom_de_fichier",
    "noms_de_fichier",
]
