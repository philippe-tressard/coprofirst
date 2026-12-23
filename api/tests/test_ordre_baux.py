"""L'ordre des lots d'un locataire : le logement d'abord, puis par nature et numéro (#3955)."""

from __future__ import annotations

from app.models.core import TypeLot
from app.routers.bailleur.arrivants import baux_du_conseil
from tests.aides_location import arrivant_saisi, conseil, lot_neuf


def _bail(session, cs, numero: str, type_lot: TypeLot, nom: str):
    lot = lot_neuf(session, numero)
    lot.type = type_lot
    session.add(lot)
    session.commit()
    return arrivant_saisi(session, cs, lot, locataire_nom=nom)


def test_le_logement_puis_les_caves_puis_les_parkings_par_numero(session):
    cs = conseil(session)
    voulu = {
        n: _bail(session, cs, n, t, "Durand").id
        for n, t in (
            ("490", TypeLot.parking),
            ("1002", TypeLot.cave),
            ("89", TypeLot.parking),
            ("433", TypeLot.cave),
            ("207", TypeLot.appartement),
        )
    }
    #  Une autre personne, plus récente : son bloc reste devant, et ne se mêle pas.
    autre = _bail(session, cs, "300", TypeLot.parking, "Martin").id

    servis = [b.id for b in baux_du_conseil(cs, session)]
    assert servis == [autre] + [voulu[n] for n in ("207", "433", "1002", "89", "490")]
