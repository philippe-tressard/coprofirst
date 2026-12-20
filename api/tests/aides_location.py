"""Un lot neuf et le lien d'un compte à ce lot — les deux gestes des tests de location.

`test_bail_lot_du_bailleur` et `test_locataire_arrivant` les écrivaient chacun (#3778,
plafond de clones de `api/tests`) : ils vivent ici, une fois.
"""

from __future__ import annotations

from app.models.core import Lot, TypeLien, UserLot


def lot_neuf(session, numero: str) -> Lot:
    """Un lot, seul — sans bâtiment ni lien."""
    lot = Lot(numero=numero)
    session.add(lot)
    session.commit()
    session.refresh(lot)
    return lot


def rattacher_au_lot(session, user, lot, type_lien: TypeLien, actif: bool = True) -> None:
    """Lie ce compte à ce lot, sous cette nature de lien."""
    session.add(UserLot(user_id=user.id, lot_id=lot.id, type_lien=type_lien, actif=actif))
    session.commit()
    session.refresh(user)
