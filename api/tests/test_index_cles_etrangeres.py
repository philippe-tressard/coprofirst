"""Les clés étrangères filtrées portent un index, et la base migrée a ceux des modèles (#3430).

PostgreSQL n'indexe pas une clé étrangère de lui-même : les modèles en déclaraient 24
sur 147, et le fil d'une affaire, les lots d'un compte, la cloche se lisaient par
balayage. Rien ne comparait les index d'une base migrée à ceux des modèles.

## Ce que ce fichier tient

- les clés de `INDEXEES` (les plus filtrées) ont leur index aux modèles ;
- le nombre de clés étrangères SANS index ne monte pas : `PLAFOND`, décroissant —
  une clé neuve se déclare indexée, ou fait échouer ce test ;
- une base à l'état de la production d'avant 0362 (le schéma, sans ces index, marquée
  0360) reçoit par `alembic upgrade head` exactement les index des modèles, dans les
  deux sens.
"""

from __future__ import annotations

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel

import app.models.core  # noqa: F401 — toutes les tables
from app.utils.revision_base import config_alembic
from app.utils.schema_initial import poser_si_neuve
from tests.aides_base import adresse_de_test

#: Les clés étrangères les plus filtrées, indexées par la migration 0362.
INDEXEES = (
    ("ticket_evolution", "ticket_id"),
    ("message_ticket", "ticket_id"),
    ("document", "ticket_id"),
    ("user_lot", "user_id"),
    ("user_lot", "lot_id"),
    ("notification", "destinataire_id"),
    ("vote_sondage", "sondage_id"),
    ("vote_idee", "idee_id"),
    ("location_bail", "locataire_id"),
    ("refresh_token", "user_id"),
)

#: Les clés étrangères encore sans index, comptées par `cles_sans_index` (13/12/2026 :
#: 125 avant 0362, 115 après). Petites tables de référence et colonnes d'audit, pour
#: l'essentiel ; il ne fait que baisser — l'abaisser quand une clé reçoit son index.
PLAFOND = 115


def _couvertes(table) -> set[str]:
    """Les colonnes en tête d'un index, d'une contrainte d'unicité ou de la clé primaire."""
    tetes = {list(i.columns)[0].name for i in table.indexes if i.columns}
    tetes |= {
        list(c.columns)[0].name
        for c in table.constraints
        if c.__class__.__name__ in ("UniqueConstraint", "PrimaryKeyConstraint") and c.columns
    }
    return tetes


def cles_sans_index() -> list[tuple[str, str]]:
    return sorted(
        (table.name, colonne.name)
        for table in SQLModel.metadata.tables.values()
        for colonne in table.columns
        if colonne.foreign_keys and colonne.name not in _couvertes(table)
    )


def test_les_cles_les_plus_filtrees_sont_indexees_aux_modeles():
    sans = set(cles_sans_index())
    oubliees = [cle for cle in INDEXEES if cle in sans]
    assert not oubliees, f"Ces clés ont perdu leur index au modèle (`index=True`) : {oubliees}"


def test_le_nombre_de_cles_sans_index_ne_monte_pas():
    sans = cles_sans_index()
    assert len(sans) <= PLAFOND, (
        f"{len(sans)} clés étrangères sans index, plafond {PLAFOND} : une clé neuve se "
        "déclare `index=True` (et sa migration), sauf petite table de référence."
    )
    assert len(sans) == PLAFOND, f"{len(sans)} clés sans index : abaisser `PLAFOND` à {len(sans)}"


def _index_de_la_base(url: str) -> set[tuple[str, str]]:
    moteur = create_engine(url, poolclass=NullPool)
    try:
        with moteur.connect() as c:
            lecteur = inspect(c)
            return {
                (table, i["name"])
                for table in lecteur.get_table_names()
                for i in lecteur.get_indexes(table)
                if not i.get("duplicates_constraint")
            }
    finally:
        moteur.dispose()


@pytest.mark.avec_base
def test_une_base_d_avant_0362_recoit_les_index_des_modeles():
    adresse, retirer = adresse_de_test()
    try:
        assert poser_si_neuve(adresse) == "posee"
        moteur = create_engine(adresse, poolclass=NullPool)
        try:
            #  L'état de la production : le schéma, sans ces index, marquée 0361.
            with moteur.begin() as c:
                for table, colonne in INDEXEES:
                    c.execute(
                        text(f'DROP INDEX "ix_{table}_{colonne}"')
                    )  # identifiants : constantes
                c.execute(text("UPDATE alembic_version SET version_num = '0361'"))
            config = config_alembic()
            with moteur.begin() as connexion:
                config.attributes["connection"] = connexion
                command.upgrade(config, "head")
        finally:
            moteur.dispose()
        base = _index_de_la_base(adresse)
    finally:
        retirer()
    modeles = {
        (table.name, i.name) for table in SQLModel.metadata.tables.values() for i in table.indexes
    }
    base -= {("alembic_version", n) for _, n in base}
    assert {(t, f"ix_{t}_{c}") for t, c in INDEXEES} <= base, "0362 n'a pas posé ses index"
    assert modeles - base == set(), f"index des modèles absents de la base : {modeles - base}"
    assert base - modeles == set(), f"index de la base inconnus des modèles : {base - modeles}"
