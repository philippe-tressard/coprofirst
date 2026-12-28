"""Le fichier des lots, la validation d'un compte et ce qu'elle lui donne — pour les tests qui jugent
à qui un nom attribue un lot (`test_lots_du_nom.py`, `test_homonymes.py`)."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import Lot, LotImport, RoleUtilisateur, StatutLotImport, UserLot
from tests.aides_http import client_http


@pytest.fixture()
def cs(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def ligne_du_fichier(s: Session, numero: str, nom: str, *, avec_lot=False, **champs) -> int:
    lot = Lot(numero=numero) if avec_lot else None
    if lot:
        s.add(lot)
        s.flush()
        champs = {"lot_id": lot.id, "statut": StatutLotImport.resolu} | champs
    ligne = LotImport(numero=numero, type_raw="AP", nom_coproprietaire=nom, **champs)
    s.add(ligne)
    s.commit()
    return ligne.id


def lots_du_compte(moteur, user_id: int) -> dict[str, str]:
    with Session(moteur) as s:
        liens = s.exec(
            select(Lot.numero, UserLot.type_lien)
            .join(Lot, Lot.id == UserLot.lot_id)
            .where(UserLot.user_id == user_id, UserLot.actif)
        ).all()
        return {numero: nature.value for numero, nature in liens}


def valider_le_compte(cs, user_id: int, **corps) -> dict:
    r = cs.post(f"/admin/comptes/{user_id}/traiter", json={"action": "valider", **corps})
    assert r.status_code == 200, r.text
    return r.json()
