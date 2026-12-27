"""Qui lit la fiche d'une personne extérieure à qui un badge du lot est confié (#4181).

La fiche (`utils/acces_personne_exterieure`) se lit du conseil et des copropriétaires du lot.
Une vente y ajoute une borne : qui est entré par elle lit que le badge est confié, sans la
fonction, le nom ni les coordonnées notés AVANT son arrivée.

| Lecteur | Fiche d'avant la vente | Fiche d'après |
|---|---|---|
| le conseil, l'administrateur | lue | lue |
| le copropriétaire déjà là ce jour-là | lue | lue |
| l'acheteur, et qui est entré depuis | tue | lue |
| vente de plus de deux ans, qui ne dit plus qui est entré | tue à tous, conseil excepté | lue |
| lot sans vente enregistrée | lue | lue |

La date d'arrivée se lit à `ventes.lu_depuis`, comme pour l'historique d'un bail : elle ne
s'écrit pas ici. Celle de la fiche est celle de la remise ; une correction ne la change pas.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional

from sqlmodel import Session

from app.auth.deps import est_moderateur
from app.models.acces import PersonneExterieure
from app.models.core import Utilisateur


def lecteur_des_fiches(
    session: Session, lecteur: Optional[Utilisateur]
) -> Callable[[Optional[int], PersonneExterieure], bool]:
    """`(lot, fiche) -> la lit-il ?`, l'histoire de chaque lot lue une fois. Sans lecteur, non."""
    from app.utils.ventes import lu_depuis

    if lecteur is None:
        return lambda _lot_id, _fiche: False
    if est_moderateur(lecteur):
        return lambda _lot_id, _fiche: True
    bornes: dict[Optional[int], Optional[datetime]] = {}

    def lit(lot_id: Optional[int], fiche: PersonneExterieure) -> bool:
        if lot_id not in bornes:
            dates = lu_depuis(session, lecteur.id, lot_id) if lot_id else ()
            bornes[lot_id] = max((d for d in dates if d), default=None)
        borne = bornes[lot_id]
        return borne is None or fiche.cree_le >= borne

    return lit


__all__ = ["lecteur_des_fiches"]
