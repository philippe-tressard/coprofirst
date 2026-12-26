"""Une arrivée déclarée pour les tests (#4130) : la dire, et relire ce qu'il en reste en base."""

from __future__ import annotations

from datetime import date

from app.models.copropriete import NatureLot
from app.models.core import Lot
from app.schemas_arrivee import ArriveeSaisie
from app.utils import arrivee_declaree as arrivee
from app.utils.arrivee_societe import recevoir

ACHAT = {
    "achat": True,
    "date_arrivee": "2026-12-01",
    "ancien_coproprietaire": "Ancien Luc",
    "achat_a_plusieurs": True,
    "biens": [{"nature": "logement", "numero": "12"}, {"nature": "cave"}],
}


def lot_seul(session, numero, nature=NatureLot.logement) -> Lot:
    lot = Lot(numero=numero, nature=nature)
    session.add(lot)
    session.commit()
    return lot


def declarer(session, compte, *, par_le_conseil=False, **reponses):
    recevoir(session, compte, ArriveeSaisie(**reponses), par_le_conseil=par_le_conseil)
    session.commit()
    return arrivee.arrivee_de(session, compte.id)


def reste(session, compte) -> dict | None:
    session.expire_all()
    ligne = arrivee.arrivee_de(session, compte.id)
    if ligne is None:
        return None
    return {
        "ancien": ligne.ancien_coproprietaire,
        "date": ligne.date_arrivee,
        "plusieurs": ligne.achat_a_plusieurs,
        "biens": len(arrivee.biens_de(session, ligne)),
        "traitee": ligne.traitee_le is not None,
    }


ENTIERE = {
    "ancien": "Ancien Luc",
    "date": date(2026, 12, 1),
    "plusieurs": True,
    "biens": 2,
    "traitee": False,
}
TRAITEE = {"ancien": None, "date": None, "plusieurs": None, "biens": 0, "traitee": True}
