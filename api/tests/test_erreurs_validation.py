"""Une donnée refusée par un schéma ne laisse pas sa VALEUR au journal (24/12/2026).

Le pendant de `test_erreurs_sql.py` pour pydantic et FastAPI : la trace garde le schéma,
le champ et le type d'erreur. Le témoin a la forme d'une adresse.
"""

from __future__ import annotations

import logging
import traceback

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError
from pydantic_settings import BaseSettings
from sqlmodel import SQLModel

from app import contexte, erreurs_globales
from app import main as _main  # noqa: F401 — charge tous les schémas de l'application

TEMOIN = "temoin-48213@exemple.test"


class Fiche(BaseModel):
    rang: int


class FicheSql(SQLModel):
    rang: int


class Dossier(BaseModel):
    fiches: list[Fiche]


class Reglage(BaseSettings):
    rang: int


def _lire_une_ligne():
    class Ligne:
        rang = TEMOIN

    return Fiche.model_validate(Ligne(), from_attributes=True)


CAS = {
    "schema": lambda: Fiche.model_validate({"rang": TEMOIN}),
    "schema sqlmodel": lambda: FicheSql.model_validate({"rang": TEMOIN}),
    "schema imbrique": lambda: Dossier.model_validate({"fiches": [{"rang": TEMOIN}]}),
    "ligne de la base": _lire_une_ligne,
    "construction": lambda: Fiche(rang=TEMOIN),
    "reglage": lambda: Reglage(rang=TEMOIN),
}


def _muet(texte: str) -> None:
    assert "temoin" not in texte and "48213" not in texte, texte[-600:]


@pytest.mark.parametrize("cas", CAS)
def test_la_trace_tait_la_valeur_et_dit_le_champ(cas):
    with pytest.raises(ValidationError) as levee:
        CAS[cas]()
    trace = "".join(traceback.format_exception(levee.value))
    _muet(trace)
    _muet(repr(levee.value))
    assert "rang" in trace and "int_parsing" in trace, trace[-600:]


@pytest.mark.parametrize("cas", ["route", "reponse", "reponse en liste", "enchainee"])
def test_ni_le_journal_de_l_api_ni_ce_qu_uvicorn_ecrit(caplog, cas):
    app = FastAPI()
    erreurs_globales.installer(app)

    @app.get("/route")
    def route():
        CAS["schema"]()

    @app.get("/reponse", response_model=Fiche)
    def reponse():
        return {"rang": TEMOIN}

    @app.get("/liste", response_model=list[Fiche])
    def liste():
        return [{"rang": 1}, {"rang": TEMOIN}]

    @app.get("/enchainee")
    def enchainee():
        try:
            CAS["schema"]()
        except ValidationError as exc:
            raise RuntimeError(f"lecture abandonnée : {exc}") from exc

    chemin = {"reponse en liste": "/liste"}.get(cas, f"/{cas}")
    with caplog.at_level(logging.ERROR):
        rendu = TestClient(app, raise_server_exceptions=False).get(chemin)
    assert rendu.status_code == 500
    _muet(rendu.text)
    _muet(caplog.text)
    assert "rang" in caplog.text and "int_parsing" in caplog.text, caplog.text[-600:]
    #  L'exception remonte au serveur, qui l'écrit à son tour dans SON journal.
    with pytest.raises(Exception) as remontee:
        TestClient(app).get(chemin)
    _muet("".join(traceback.format_exception(remontee.value)))


def test_ni_le_journal_d_une_tache_planifiee(caplog):
    with caplog.at_level(logging.ERROR):
        contexte.pour_chaque_copropriete(CAS["schema"], "essai")()
    assert "ECHEC" in caplog.text and "int_parsing" in caplog.text
    _muet(caplog.text)


def test_un_refus_de_saisie_ne_change_pas():
    """Le 422 rend à l'appelant ce qu'IL a envoyé : sa forme est celle du contrat."""
    app = FastAPI()
    erreurs_globales.installer(app)

    @app.post("/saisie")
    def saisie(corps: Fiche):
        return corps

    rendu = TestClient(app).post("/saisie", json={"rang": TEMOIN})
    assert rendu.status_code == 422
    assert rendu.json()["detail"][0]["input"] == TEMOIN


def _descendants(classe: type) -> set[type]:
    return {d for c in classe.__subclasses__() for d in {c} | _descendants(c)}


def test_tout_schema_de_l_application_tait_sa_valeur():
    """🔒 Un schéma créé avant le réglage, ou qui le défait, laisserait passer la valeur."""
    schemas = [c for c in _descendants(BaseModel) if c.__module__.startswith("app.")]
    assert len(schemas) > 300, len(schemas)
    parlants = [
        f"{c.__module__}.{c.__name__}"
        for c in schemas
        if not c.model_config.get("hide_input_in_errors")
    ]
    assert not parlants, f"{len(parlants)} schéma(s) : {sorted(parlants)[:10]}"
