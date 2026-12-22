"""Le relevé des secondes connexions d'une requête, et sa liste déclarée (#3899).

Le relevé (`aides_connexions`) tourne sur toute la suite ; ce fichier tient :
- le témoin : une requête servie par l'intergiciel de la production, qui lit par sa
  session puis en ouvre une seconde, est vue — et celle qui ne lit que par la sienne
  ne l'est pas ;
- la liste : chaque entrée de `SECONDES_CONNEXIONS` nomme une fonction du dépôt, avec
  sa raison — une entrée corrigée s'en retire, la liste ne fait que baisser.
"""

from __future__ import annotations

import ast
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from app import contexte
from app.database import get_session
from tests.aides_connexions import SECONDES_CONNEXIONS, secondes_attendues

_APP = Path(__file__).resolve().parent.parent / "app"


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


def _fonctions(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    return {
        n.name for n in ast.walk(arbre) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    }


def test_chaque_seconde_connexion_declaree_existe():
    ecarts = []
    for site, raison in SECONDES_CONNEXIONS.items():
        fichier, _, fonction = site.partition(":")
        if not raison.strip():
            ecarts.append(f"{site} : sans raison")
        elif not (_APP / fichier).is_file() or fonction not in _fonctions(_APP / fichier):
            ecarts.append(f"{site} : ne nomme plus une fonction de app/ — à retirer")
    assert not ecarts, "\n".join(ecarts)
