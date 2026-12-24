"""Le parc des accès nomme un lot comme la porte commune, dans la langue du lecteur (#3784).

Le lot d'un badge se composait par `batiments.libelle_lot` : « Appartement 214 » à un lecteur
anglais, « Logement 214 » sur la fiche du même lot. Il se nomme maintenant par
`libelles_lot.nom_du_lot(lot, langue)`. Les gardes qui refusent le retour de la copie :
`test_nom_du_lot_source_unique.py`.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import RoleUtilisateur, Telecommande, Vigik
from app.utils.libelles_lot import nom_du_lot
from tests.aides_base import rattacher_un_lot
from tests.aides_http import base_http, client_http


def _parc(langue: str) -> tuple[dict, set[str]]:
    """Le parc des badges lu par le conseil — un Vigik sur un logement, une télécommande sur
    une place de parking — et les noms que la porte donne aux deux lots."""
    with base_http() as moteur:
        http, moi = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
        with Session(moteur) as s:
            logement = rattacher_un_lot(s, moi, numero="214")
            place = Lot(numero="450", type=TypeLot.parking, nature=NatureLot.parking)
            s.add(place)
            s.flush()
            s.add(Vigik(code="V-214", user_id=moi, lot_id=logement.id))
            s.add(Telecommande(code="T-450", user_id=moi, lot_id=place.id))
            s.commit()
            noms = {nom_du_lot(lot, langue) for lot in s.exec(select(Lot)).all()}
        vigik = http.get("/acces/admin/vigiks")
        telecommande = http.get("/acces/admin/telecommandes")
    assert vigik.status_code == telecommande.status_code == 200, (vigik.text, telecommande.text)
    return {
        "vigik": vigik.json()[0]["lot_libelle"],
        "telecommande": telecommande.json()[0]["lot_libelle"],
    }, noms


@pytest.mark.parametrize(
    ("langue", "attendu"),
    [
        ("fr", {"vigik": "Logement (lot\u00a0214)", "telecommande": "Parking (lot\u00a0450)"}),
        (
            "en",
            {"vigik": "Dwelling (unit\u00a0214)", "telecommande": "Parking space (unit\u00a0450)"},
        ),
    ],
)
def test_le_parc_nomme_le_lot_dans_la_langue_du_lecteur(langue, attendu):
    assert _parc(langue)[0] == attendu


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_parc_nomme_le_lot_comme_la_porte(langue):
    """Un seul nom : celui de `nom_du_lot`, celui de la fiche du lot et des charges."""
    lu, noms = _parc(langue)
    assert set(lu.values()) == noms
