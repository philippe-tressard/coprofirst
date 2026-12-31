"""Une personne SANS compte que le site connaît, et la demande de badge que le conseil saisit pour
elle (#4370, #4404) : un locataire que seul son bail décrit, un propriétaire que seul le fichier des
lots nomme.
"""

from __future__ import annotations

from app.models.bailleur import LocationBail
from app.models.copropriete import NatureLot
from app.models.lot_import import LotImport
from tests.aides_badges import lot_de_nature
from tests.aides_horloge import il_y_a_jours

LOCATAIRE, PROPRIETAIRE = "Claire MOREL", "Paul RENARD"


def louer_sans_compte(scene, *, lot=None, bailleur=True) -> int:
    with scene.session() as s:
        bail = LocationBail(
            lot_id=lot or scene.logement,
            bailleur_id=scene.proprio_id if bailleur else None,
            locataire_prenom="Claire",
            locataire_nom="Morel",
            locataire_email="claire.morel@exemple.test",
            date_entree=il_y_a_jours(100).date(),
        )
        s.add(bail)
        s.commit()
        return bail.id


def posseder_sans_compte(scene, numero="112") -> int:
    """Un lot que seul le fichier du syndic donne à son propriétaire."""
    with scene.session() as s:
        lot = lot_de_nature(s, numero, NatureLot.logement, batiment_id=scene.batiment)
        s.add(
            LotImport(numero=numero, type_raw="AP", nom_coproprietaire="RENARD Paul", lot_id=lot.id)
        )
        s.commit()
        return lot.id


def saisir(scene, reference, lot, attendu=201, qui=None, **corps):
    r = (qui or scene.conseil).post(
        "/acces/demandes",
        json={
            "fiche_sans_compte": reference,
            "lot_id": lot,
            "type": "vigik",
            "raison": "supplementaire",
            **corps,
        },
    )
    assert r.status_code == attendu, r.text
    return r.json()
