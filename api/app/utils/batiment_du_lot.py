"""Le bâtiment qui SITUE un lot (#4022) : celui de l'acte, sinon celui qui le dessert.

L'acte ne range un parking ou une cave d'un sous-sol commun dans aucun bâtiment. On y descend
pourtant par un ascenseur, qui est à un bâtiment (`Lot.circulation_perimetre_id`) : « Bât. 4 (A) ·
SS 2 » dit où aller, un tiret ne dit rien. Le plan montrait déjà la portion de ce bâtiment
(#4019) pendant que « Mes lots », les fiches et l'administration le taisaient.

🔴 C'est une SITUATION, jamais un rattachement : `Lot.batiment_id` reste ce que l'acte dit. Les
droits, les destinataires, les tantièmes et `batiment_nom` ne lisent pas ce module.

Un lot sans desserte, ou dont la desserte est à plusieurs bâtiments, n'est situé dans aucun.
"""

from __future__ import annotations

from typing import Iterable, Optional

from sqlmodel import Session, select

from app.models.copropriete import Batiment, Lot
from app.utils.batiments import libelle_batiment_ou
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.perimetres import arbre, batiments_cibles


def batiment_par_noeud(noeuds: set[int]) -> dict[int, int]:
    """« Bât. 4 › Ascenseur » → le bâtiment 4. Un nœud d'aucun bâtiment, ou de plusieurs, manque."""
    codes = {n.id: n.code for n in arbre().values() if n.id in noeuds}
    cibles = {ident: batiments_cibles([code]) for ident, code in codes.items()}
    return {ident: min(batis) for ident, batis in cibles.items() if len(batis) == 1}


def ids_situants(lots: Iterable[Lot]) -> dict[int, int]:
    """`{lot: bâtiment}`, sans aucune requête : l'arbre des périmètres est en cache."""
    lots = list(lots)
    desservis = {lot.circulation_perimetre_id for lot in lots if lot.batiment_id is None}
    par_noeud = batiment_par_noeud(desservis - {None})
    situes = {
        lot.id: lot.batiment_id or par_noeud.get(lot.circulation_perimetre_id) for lot in lots
    }
    return {ident: batiment for ident, batiment in situes.items() if batiment is not None}


def situations(
    session: Session, lots: Iterable[Lot], langue: str = LANGUE_PAR_DEFAUT
) -> dict[int, Optional[str]]:
    """`{lot: « Bât. 4 (A) »}` — une requête pour toute la liste. Un lot non situé manque."""
    situes = ids_situants(lots)
    if not situes:
        return {}
    noms = {
        b.id: libelle_batiment_ou(b, None, langue=langue)
        for b in session.exec(select(Batiment).where(Batiment.id.in_(set(situes.values())))).all()  # type: ignore[union-attr]
    }
    return {ident: noms.get(batiment) for ident, batiment in situes.items()}


def situation_du_lot(
    session: Session, lot: Optional[Lot], langue: str = LANGUE_PAR_DEFAUT
) -> Optional[str]:
    """Le même pour un seul lot : ce que la session a déjà lu ne se relit pas."""
    ident = ids_situants([lot]).get(lot.id) if lot else None
    batiment = session.get(Batiment, ident) if ident else None
    return libelle_batiment_ou(batiment, None, langue=langue)


__all__ = ["batiment_par_noeud", "ids_situants", "situation_du_lot", "situations"]
