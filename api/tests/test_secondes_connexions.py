"""Le témoin du relevé des secondes connexions d'une requête (#3899).

Le relevé (`aides_connexions`) tourne sur toute la suite ; ce fichier tient le témoin :
une requête servie par l'intergiciel de la production, qui lit par sa session puis en
ouvre une seconde, est vue — et celle qui ne lit que par la sienne ne l'est pas. La
liste déclarée se juge sans base : `test_secondes_connexions_declarees.py`.
"""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from app import contexte
from app.database import get_session
from tests.aides_connexions import secondes_attendues


def _application() -> TestClient:
    mini = FastAPI()

    @mini.get("/une")
    def une(session: Session = Depends(get_session)):
        session.exec(text("select 1"))
        session.exec(text("select 2"))
        return {}

    @mini.get("/deux")
    def deux(session: Session = Depends(get_session)):
        session.exec(text("select 1"))
        with contexte.nouvelle_session() as autre:
            autre.exec(text("select 2"))
        return {}

    return TestClient(contexte.ResolutionCopropriete(mini))


def test_une_seconde_connexion_se_voit():
    """🔴 Le témoin : vu rouge sans le compte posé à l'entrée de la requête."""
    client = _application()
    with secondes_attendues() as vues:
        assert client.get("/deux").status_code == 200
    assert len(vues) == 1, f"seconde connexion non vue : {vues}"
    with secondes_attendues() as vues:
        assert client.get("/une").status_code == 200
    assert vues == [], f"une seule connexion, vue comme seconde : {vues}"
