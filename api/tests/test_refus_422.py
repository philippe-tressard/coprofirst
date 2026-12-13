"""Un refus de validation (422) se lit dans la langue de la réponse (#3307).

Un validateur Pydantic qui lève `ValueError("…")` produit un 422 dont chaque erreur porte
`msg` = « Value error, … » ; le site en garde la phrase (`detail-erreur.ts`). Le
gestionnaire `erreurs_globales.erreur_validation` la traduit quand le catalogue la
connaît — en français, le corps est celui de FastAPI, à l'octet.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, model_validator

from app import erreurs_globales
from app.utils import messages_api
from tests.aides_messages_api import erreurs_de_validation

#: Les validateurs dont le message ne s'adresse à personne : un client (app, outil) qui
#: envoie une charge malformée. Une entrée qui ne sert plus fait échouer le test.
TECHNIQUES: dict[str, str] = {
    "routers/telemetry_collecte.py": "canal et appareil d'une mesure envoyée par une app",
    "utils/push/envoi.py": "jeton d'un appareil, envoyé par l'app",
    "config.py": "réglages lus au démarrage, jamais une requête",
}


def test_l_extraction_voit_les_validateurs():
    """Cas zéro : une portée cassée rendrait tout « au catalogue »."""
    assert len(erreurs_de_validation()) >= 5


def test_chaque_message_de_validation_est_au_catalogue():
    trouves = erreurs_de_validation()
    absents = sorted(
        f"{d.rel}:{d.ligne} « {d.texte} »"
        for d in trouves
        if d.rel not in TECHNIQUES and d.texte not in messages_api.catalogue().par_phrase
    )
    assert not absents, (
        "Message de validation (422) absent de `utils/messages_api.json` — l'ajouter, ou "
        "déclarer le module dans TECHNIQUES s'il ne s'adresse à personne :\n  "
        + "\n  ".join(absents)
    )
    perimes = sorted(set(TECHNIQUES) - {d.rel for d in trouves})
    assert not perimes, f"TECHNIQUES ne sert plus : {perimes}"


class _Corps(BaseModel):
    note: int

    @model_validator(mode="after")
    def _bornes(self):
        if not 1 <= self.note <= 5:
            raise ValueError("La note doit être entre 1 et 5")
        return self


def _client(langue: str) -> TestClient:
    application = FastAPI()
    erreurs_globales.installer(application)

    @application.post("/essai")
    def essai(corps: _Corps):
        return corps

    @application.middleware("http")
    async def langue_du_compte(request, appel_suivant):
        request.state.langue_du_compte = langue
        return await appel_suivant(request)

    return TestClient(application)


def _msg(langue: str) -> str:
    reponse = _client(langue).post("/essai", json={"note": 9})
    assert reponse.status_code == 422, reponse.text
    (erreur,) = reponse.json()["detail"]
    return erreur["msg"]


def test_en_anglais_le_message_se_traduit():
    assert _msg("en") == "Value error, The rating must be between 1 and 5"


def test_en_francais_le_message_est_celui_de_fastapi():
    assert _msg("fr") == "Value error, La note doit être entre 1 et 5"


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_une_erreur_de_pydantic_passe_telle_quelle(langue):
    reponse = _client(langue).post("/essai", json={})
    assert reponse.status_code == 422
    assert reponse.json()["detail"][0]["type"] == "missing"


def test_le_gestionnaire_est_branche():
    application = FastAPI()
    erreurs_globales.installer(application)
    assert application.exception_handlers[RequestValidationError] is (
        erreurs_globales.erreur_validation
    )
