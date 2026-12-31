"""Le nom qu'une ligne du fichier des lots porte vaut-il ENCORE ? (#4128)

Après une vente, la ligne d'import du lot garde le nom que portait l'ancien fichier du
syndic. L'export le savait (#4030), les autres lecteurs non : le nom périmé rattachait encore
un compte, un locataire ou une télécommande à un lot vendu — donc ses badges et ses documents.

## La règle, écrite une fois

Une ligne est **périmée** quand son lot a des comptes copropriétaires et qu'elle n'en nomme
AUCUN. Un seul compte nommé suffit à la garder : le conjoint cité sans compte reste reconnu — sauf
après une vente enregistrée, où le conseil le rattache lui-même : il a peut-être vendu sa part.

| Ce que l'application sait du lot | La ligne |
|---|---|
| une vente enregistrée APRÈS l'import, dont l'acheteur n'est pas nommé (#4129) | périmée |
| elle nomme un vendeur de la dernière vente, pas l'acheteur | périmée, même importée depuis : le fichier du syndic suit avec retard |
| elle ne nomme pas l'acheteur, et la vente ne sait pas qui a vendu (il n'était pas inscrit) | périmée de même, tant que la vente connaît l'acheteur |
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

from app.models.core import LotImport, StatutLotImport, UserLot, Utilisateur
from app.utils.comptes import est_compte_technique
from app.utils.nom_valide import cle_de, cles_de, nom_de
from app.utils.rapprochement_noms import _cle_de_nom, _matches_user, nomme_la_personne
from app.utils.vente_liens import COPROPRIETAIRES
from app.utils.ventes import DerniereVente, Identite, dernieres_ventes


def est_nomme(nom_du_fichier: Optional[str], compte: Utilisateur | Identite) -> bool:
    """Le fichier nomme-t-il ce compte, ou cette personne sans compte ?"""
    if _matches_user(nom_du_fichier or "", cles_de(compte)):
        return True
    return _est_sa_societe(nom_du_fichier, compte)


def est_nomme_en_entier(nom_du_fichier: Optional[str], compte: Utilisateur | Identite) -> bool:
    """Le fichier nomme-t-il CETTE personne, prénom compris ? `est_nomme` rapproche un foyer : la
    fille qui achète à son père porte son nom (#4404). Une société n'a pas de prénom."""
    famille, prenom = nom_de(compte)
    if not prenom.strip():
        return _cle_de_nom(famille) == _cle_de_nom(nom_du_fichier)
    return nomme_la_personne(nom_du_fichier, famille, prenom) or _est_sa_societe(
        nom_du_fichier, compte
    )


def _est_sa_societe(nom_du_fichier: Optional[str], compte: Utilisateur | Identite) -> bool:
    """Une SCI au fichier, son gérant pour compte : c'est le même copropriétaire."""
    societe = _cle_de_nom(compte.societe)
    return bool(societe) and societe in _cle_de_nom(nom_du_fichier)


def comptes_coproprietaires(session: Session) -> dict[int, list[Utilisateur]]:
    """`{lot: ses comptes copropriétaires}`, lus une fois pour tous les lots."""
    comptes: dict[int, list[Utilisateur]] = defaultdict(list)
    for lot_id, compte in session.exec(
        select(UserLot.lot_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(UserLot.actif == True, UserLot.type_lien.in_(COPROPRIETAIRES))  # noqa: E712
    ).all():
        comptes[lot_id].append(compte)
    return comptes


def _dementie_par_la_vente(ligne: LotImport, vente: Optional[DerniereVente]) -> bool:
    if vente is None or any(est_nomme(ligne.nom_coproprietaire, a) for a in vente.acheteurs):
        return False
    if ligne.importe_le is None or ligne.importe_le <= vente.enregistree_le:
        return True
    if not vente.vendeurs:
        #  Vendeur non inscrit : rien ne dit que ce nom, qui n'est pas l'acheteur, n'est pas le sien.
        return bool(vente.acheteurs)
    return any(est_nomme(ligne.nom_coproprietaire, v) for v in vente.vendeurs)


def est_perimee(
    ligne: LotImport, comptes: list[Utilisateur], vente: Optional[DerniereVente]
) -> bool:
    """La règle du module — `comptes` : les copropriétaires inscrits du lot de cette ligne ;
    `vente` : la dernière enregistrée sur ce lot."""
    #  Un compte technique n'habite pas la résidence : il n'a rien acheté.
    acquereurs = [c for c in comptes if not est_compte_technique(c)]
    if not ligne.nom_coproprietaire:
        return False
    if any(est_nomme(ligne.nom_coproprietaire, c) for c in acquereurs):
        return False
    if _dementie_par_la_vente(ligne, vente):
        return True
    if not acquereurs:
        return False
    fichier_plus_recent = (
        ligne.statut != StatutLotImport.resolu
        and ligne.importe_le is not None
        and all(c.cree_le < ligne.importe_le for c in acquereurs)
    )
    return not fichier_plus_recent


def _a_rattacher_a_la_main(
    ligne: LotImport, compte: Utilisateur | Identite, vente: Optional[DerniereVente]
) -> bool:
    """Après une vente, une ligne ne rattache plus d'office que l'acheteur (#4129) : elle peut
    nommer, à côté de qui est resté, le vendeur d'une part que la vente ne connaît pas — il
    n'était pas inscrit. Un fichier plus récent que la vente est cru de nouveau quand elle a
    oublié ses parties, deux ans après."""
    if vente is None:
        return False
    lui = cle_de(compte)
    if any(lui == (_cle_de_nom(a.nom), _cle_de_nom(a.prenom)) for a in vente.acheteurs):
        return False
    if ligne.importe_le is None or ligne.importe_le <= vente.enregistree_le:
        return True
    return bool(vente.acheteurs or vente.vendeurs)


def lecteur_des_perimees(session: Session) -> Callable[..., bool]:
    """`périmée(ligne)`, pour qui en juge plusieurs : comptes et ventes sont lus une fois.
    `périmée(ligne, compte)`, pour qui va RATTACHER ce compte d'après elle."""
    comptes, ventes = comptes_coproprietaires(session), dernieres_ventes(session)

    def perimee(ligne: LotImport, compte: Utilisateur | Identite | None = None) -> bool:
        vente = ventes.get(ligne.lot_id)
        actuels = comptes.get(ligne.lot_id, [])
        if est_perimee(ligne, actuels, vente):
            return True
        if compte is None or getattr(compte, "id", None) in {c.id for c in actuels}:
            return False
        return _a_rattacher_a_la_main(ligne, compte, vente)

    return perimee


__all__ = [
    "comptes_coproprietaires",
    "est_nomme",
    "est_nomme_en_entier",
    "est_perimee",
    "lecteur_des_perimees",
]
