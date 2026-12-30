"""Un lot neuf et le lien d'un compte à ce lot — les deux gestes des tests de location.

`test_bail_lot_du_bailleur` et `test_locataire_arrivant` les écrivaient chacun (#3778,
plafond de clones de `api/tests`) : ils vivent ici, une fois. Le conseil et l'arrivant
qu'il saisit servent aussi `test_acces_par_le_conseil` (#3934).
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models.acces import RemiseAcces
from app.models.core import LocationBail, Lot, TypeLien, UserLot, Vigik
from app.utils.lots_rattaches import lien_compte_lot, poser_titre

#  Le jour d'entrée des arrivants saisis par le conseil.
ARRIVEE = date(2026, 12, 15)


def lot_neuf(session, numero: str) -> Lot:
    """Un lot, seul — sans bâtiment ni lien."""
    lot = Lot(numero=numero)
    session.add(lot)
    session.commit()
    session.refresh(lot)
    return lot


def rattacher_au_lot(session, user, lot, type_lien: TypeLien, actif: bool = True) -> None:
    """Lie ce compte à ce lot, sous cette nature de lien. Déjà rattaché, son lien change de
    titre : un compte n'en a qu'un par lot (`uq_user_lot`, #4368)."""
    lien = lien_compte_lot(session, user.id, lot.id) or UserLot(user_id=user.id, lot_id=lot.id)
    poser_titre(lien, type_lien)
    lien.actif = actif
    session.add(lien)
    session.commit()
    session.refresh(user)


def conseil(session):
    """Un membre du conseil syndical."""
    from tests.aides_base import compte

    return compte(session, prefixe="cs", roles_json="conseil_syndical")


def arrivant_saisi(session, auteur, lot, **champs):
    """Le bail d'un nouveau locataire, saisi par `auteur` sur `lot` (« Durand » par défaut)."""
    from app.routers.bailleur.arrivants import ArrivantCreate, enregistrer_arrivant
    from tests.conftest import requete_de_test

    data = ArrivantCreate(
        lot_ids=[lot.id], **{"date_entree": ARRIVEE, "locataire_nom": "Durand", **champs}
    )
    (servi,) = enregistrer_arrivant(requete_de_test("/bailleur/arrivants"), data, auteur, session)
    return servi


def bail_de(session, compte, lot, **champs) -> LocationBail:
    """Un bail au nom de ce compte, écrit tel quel."""
    bail = LocationBail(lot_id=lot.id, locataire_id=compte.id, **champs)
    session.add(bail)
    session.commit()
    return bail


def vigik_du_lot(session, lot, code: str, **champs) -> Vigik:
    """Un badge du registre, posé sur ce lot."""
    badge = Vigik(code=code, lot_id=lot.id, **champs)
    session.add(badge)
    session.commit()
    session.refresh(badge)
    return badge


def en_main(session, badge) -> tuple:
    """Où est ce badge : chez le locataire ?, par quel bail, au nom de quel compte."""
    session.refresh(badge)
    return (badge.chez_locataire, badge.bail_id, badge.user_id)


def gestes_traces(session, badge) -> list[tuple]:
    """Ses remises et ses retours, dans l'ordre : le geste, le bail, l'auteur."""
    type_acces = "vigik" if isinstance(badge, Vigik) else "telecommande"
    lignes = session.exec(
        select(RemiseAcces)
        .where(RemiseAcces.objet_id == badge.id, RemiseAcces.type_acces == type_acces)
        .order_by(RemiseAcces.id)
    ).all()
    return [(r.geste, r.bail_id, r.acteur_id) for r in lignes]


def refus_leve(appel) -> tuple[int, str]:
    """Le code et le motif du refus que lève cet appel."""
    with pytest.raises(HTTPException) as refus:
        appel()
    return refus.value.status_code, refus.value.detail
