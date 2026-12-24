"""La base répond-elle ? La question de `/health`, sur laquelle quatre scripts décident d'un
basculement de production, et que l'annonce de l'état du site pose aussi (#3735).

L'installation commune (`degrade`, 503 sans aucune base) : `test_etancheite_installation_commune`
et `test_installation_commune_declaration`."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import contexte, contrat
from app.main import app as application
from app.utils import etat_base


def _sans_base(monkeypatch):
    def refuser():
        raise OSError("connexion refusée")

    monkeypatch.setattr(contexte, "nouvelle_session", refuser)


def test_une_base_qui_repond():
    assert etat_base.etat() == etat_base.OK
    reponse = TestClient(application).get("/health")
    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok", "version": contrat.VERSION_CONTRAT}


def test_une_base_muette_repond_503_et_jamais_500(monkeypatch):
    _sans_base(monkeypatch)
    assert etat_base.etat() == etat_base.INDISPONIBLE
    reponse = TestClient(application, raise_server_exceptions=False).get("/health")
    assert reponse.status_code == 503
    assert reponse.json() == {
        "status": "db_unavailable",
        "detail": "Base de données indisponible",
    }


@pytest.mark.parametrize(
    ("bilan", "etat", "statut"),
    [
        ((2, 2), etat_base.OK, 200),
        ((1, 2), etat_base.DEGRADE, 200),
        ((0, 2), "db_unavailable", 503),
    ],
)
def test_une_installation_commune_ne_tombe_que_sans_aucune_base(monkeypatch, bilan, etat, statut):
    from app.installation_commune import bases_pretes

    monkeypatch.setattr(contexte, "est_commune", lambda: True)
    monkeypatch.setattr(bases_pretes, "bilan", lambda: bilan)
    assert etat_base.etat() == etat
    reponse = TestClient(application).get("/health")
    assert (reponse.status_code, reponse.json()["status"]) == (statut, etat)
