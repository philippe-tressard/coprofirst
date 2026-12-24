"""La porte ou la place d'un lot, corrigée dans Admin › Copropriété › Lots (#3860).

Elle n'était écrite que par l'import de l'état descriptif : une place mal numérotée
obligeait à tout réimporter. Tout est FICTIF : lot 962, place « 99 ».
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import engine
from app.main import app
from app.models.copropriete import Lot, NatureLot, TypeLot


def test_le_conseil_corrige_la_porte_ou_la_place(batiments, lots_jetables):
    with Session(engine) as session:
        lot = Lot(
            numero="962",
            batiment_id=batiments[0],
            type=TypeLot.parking,
            nature=NatureLot.parking,
            etage=-2,
            numero_usage="99",
            superficie=12.5,
        )
        session.add(lot)
        session.commit()
        lot_id = lot.id
    app.dependency_overrides[require_cs_or_admin] = lambda: None
    try:
        client = TestClient(app)
        corrige = client.patch(f"/lots/admin/{lot_id}/porte", json={"numero_usage": "  66 "})
        assert corrige.status_code == 200
        #  La saisie se lit sans ses blancs, et le nom du lot suit la porte (#4022).
        assert corrige.json() == {
            "numero_usage": "66",
            "nom_du_lot": "Parking 66 (lot\u00a0962)",
        }
        #  Vidée, la porte s'efface plutôt que de garder un blanc.
        vide = client.patch(f"/lots/admin/{lot_id}/porte", json={"numero_usage": " "})
        assert vide.json() == {"numero_usage": None, "nom_du_lot": "Parking (lot\u00a0962)"}
        trop_long = client.patch(f"/lots/admin/{lot_id}/porte", json={"numero_usage": "9" * 21})
        assert trop_long.status_code == 422
        assert client.patch("/lots/admin/999999/porte", json={}).status_code == 404
        client.patch(f"/lots/admin/{lot_id}/porte", json={"numero_usage": "5 & 6"})
    finally:
        app.dependency_overrides.pop(require_cs_or_admin, None)

    with Session(engine) as session:
        relu = session.get(Lot, lot_id)
        #  Le geste n'écrit que la porte : le reste de la désignation vient de l'acte.
        assert relu.numero_usage == "5 & 6"
        assert (relu.numero, relu.etage, relu.superficie) == ("962", -2, 12.5)


def test_la_correction_n_ouvre_que_la_porte():
    from app.routers.lots_admin import PorteOuPlace

    assert set(PorteOuPlace.model_fields) == {"numero_usage"}
