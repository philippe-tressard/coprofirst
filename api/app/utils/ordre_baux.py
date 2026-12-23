"""L'ordre des baux servis : chaque personne d'un tenant, son logement en premier (#3955).

Le site et les apps réunissent les baux par personne DANS L'ORDRE REÇU : l'ordre se
décide donc ici, une fois pour tous. Entre les personnes, il ne change pas (la plus
récente d'abord) ; dans un bloc : le logement, les locaux, les caves, les parkings, puis
le numéro du lot, lu comme un nombre.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.copropriete import Lot, NatureLot
from app.utils.designation_lot import NATURES_ANNEXES, nature_du_lot
from app.utils.recuperer import precharger
from app.utils.tri_naturel import cle_naturelle


def _rang(lot) -> tuple:
    """Le logement, ce qui n'est pas une annexe, la cave, le parking — puis le numéro."""
    nature = nature_du_lot(lot)
    if nature == NatureLot.logement:
        rang = 0
    elif nature not in NATURES_ANNEXES:
        rang = 1
    else:
        rang = 2 if nature == NatureLot.cave else 3
    return (rang, cle_naturelle(lot.numero))


def ranger_par_personne(session: Session, baux: list, cles: dict[int, str]) -> list:
    """Ces baux, réunis par personne (`cles` : `locataire_cle` par bail), lots rangés."""
    lots = {lot.id: lot for lot in precharger(session, Lot, {b.lot_id for b in baux})}
    personnes: dict[str, int] = {}
    for b in baux:
        personnes.setdefault(cles[b.id], len(personnes))
    return sorted(baux, key=lambda b: (personnes[cles[b.id]], _rang(lots[b.lot_id])))


__all__ = ["ranger_par_personne"]
