"""Une erreur SQL ne porte aucune VALEUR de la requête : ni au journal, ni dans sa trace,
ni dans la réponse — et garde de quoi diagnostiquer (`app/erreurs_sql`).

Les erreurs sont provoquées pour de bon, sur la base des tests, par les fabriques de
moteurs de l'application et par celle d'Alembic. Le témoin a la forme d'une adresse.
"""

from __future__ import annotations

import logging
import traceback

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import engine_from_config, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from app import contexte, dialecte, erreurs_globales
from app.database import creer_moteur
from tests.aides_base import url_des_tests

TEMOIN = "temoin-48213@exemple.test"

TABLE = (
    "create temp table essai_erreur (courriel varchar(40) constraint essai_unique unique, "
    "rang integer constraint essai_rang check (rang < 10), nom text not null)"
)
INSERER = "insert into essai_erreur (courriel, rang, nom) values (:c, :r, :n)"
BON = {"c": TEMOIN, "r": 1, "n": "x"}

#: Le cas → (requête, paramètres, code SQLSTATE, ce que l'erreur doit encore dire).
CAS = {
    "doublon": (INSERER, BON, "23505", "essai_unique"),
    "ligne refusee": (INSERER, {**BON, "c": TEMOIN + "b", "r": 99}, "23514", "essai_rang"),
    "colonne vide": (INSERER, {**BON, "c": TEMOIN + "c", "n": None}, "23502", "nom"),
    "valeur illisible": ("select cast(:v as integer)", {"v": TEMOIN}, "22P02", "integer"),
    "guillemets dans la valeur": (
        "select cast(:v as integer)",
        {"v": f'a"b"{TEMOIN}"c'},
        "22P02",
        "integer",
    ),
    "valeur trop longue": (INSERER, {**BON, "c": TEMOIN * 3}, "22001", "character varying"),
    "json illisible": ("select cast(:v as json)", {"v": f"{{{TEMOIN}"}, "22P02", "json"),
    "plusieurs lignes": (INSERER, [{**BON, "c": TEMOIN + "d"}, BON], "23505", "essai_unique"),
    "refusee avant l'envoi": ("select :v", {"v": TEMOIN + "\x00"}, None, "DataError"),
    "recherche illisible": ("select to_tsquery(:v)", {"v": f"{TEMOIN} ("}, "42601", "tsquery"),
    #  Un message écrit par du code SQL : rien n'en garantit le contenu, seul le code reste.
    "exception du serveur": (
        "do $$ begin raise exception 'refus de %', 'te' || 'moin-48' || '213'; end $$",
        {},
        "P0001",
        "RaiseException",
    ),
    "table absente": ("select :v from table_absente", {"v": TEMOIN}, "42P01", "table_absente"),
}


def _fabriques():
    url = url_des_tests()
    return {
        "application": lambda: creer_moteur(url),
        "outils": lambda: dialecte._creer_moteur(url),
        "migrations": lambda: engine_from_config(
            {"sqlalchemy.url": str(url).replace("%%", "%")}, poolclass=NullPool
        ),
    }


def _echouer(cas: str, fabrique: str = "application") -> None:
    requete, parametres, _, _ = CAS[cas]
    moteur = _fabriques()[fabrique]()
    try:
        with moteur.connect() as connexion:
            connexion.execute(text(TABLE))
            connexion.execute(text(INSERER), BON)
            connexion.execute(text(requete), parametres)
    finally:
        moteur.dispose()


@pytest.mark.parametrize("fabrique", ["application", "outils", "migrations"])
@pytest.mark.parametrize("cas", CAS)
def test_l_erreur_tait_les_valeurs_et_dit_le_diagnostic(cas, fabrique):
    requete, _, code, dit = CAS[cas]
    with pytest.raises(SQLAlchemyError) as levee:
        _echouer(cas, fabrique)
    exc = levee.value
    for texte in ("".join(traceback.format_exception(exc)), str(exc), repr(exc), repr(exc.orig)):
        assert "temoin" not in texte and "48213" not in texte, texte[-600:]
    message = str(exc)
    assert dit in message, message
    assert code is None or code in message, message
    #  La requête, sans ses valeurs : ses marqueurs restent.
    assert requete.split(" ")[0] in message and "[SQL: " in message, message


def test_une_exception_enchainee_se_tait_aussi():
    with pytest.raises(RuntimeError) as levee:
        try:
            _echouer("doublon")
        except SQLAlchemyError as exc:
            raise RuntimeError(f"import abandonné : {exc}") from exc
    trace = "".join(traceback.format_exception(levee.value))
    assert "essai_unique" in trace and "UniqueViolation" in trace
    assert "temoin" not in trace, trace[-600:]


@pytest.mark.parametrize("cas", ["doublon", "valeur illisible"])
def test_ni_le_journal_de_l_api_ni_sa_reponse(caplog, cas):
    app = FastAPI()
    erreurs_globales.installer(app)

    @app.get("/panne")
    def panne():
        _echouer(cas)

    with caplog.at_level(logging.ERROR):
        reponse = TestClient(app, raise_server_exceptions=False).get("/panne")
    assert reponse.status_code == 500 and "temoin" not in reponse.text
    assert CAS[cas][2] in caplog.text, caplog.text[-600:]
    assert "temoin" not in caplog.text


def test_ni_le_journal_d_une_tache_planifiee(caplog):
    tache = contexte.pour_chaque_copropriete(lambda: _echouer("doublon"), "essai")
    with caplog.at_level(logging.ERROR):
        tache()
    assert "ECHEC" in caplog.text and "essai_unique" in caplog.text, caplog.text[-600:]
    assert "temoin" not in caplog.text


def test_une_base_injoignable_se_diagnostique_encore():
    """Un échec de connexion ne porte aucune valeur : son message reste entier."""
    moteur = creer_moteur("postgresql+psycopg://essai@127.0.0.1:1/essai")
    with pytest.raises(SQLAlchemyError) as levee:
        moteur.connect()
    assert "127.0.0.1" in str(levee.value) and "refused" in str(levee.value).lower()
