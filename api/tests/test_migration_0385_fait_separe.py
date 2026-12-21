"""La migration 0385 reprend le fait porté par l'identifiant du compte (#3805).

Test de transition : il se retire après la MEP qui applique la 0385
(`test_migrations_livrees_sans_test.py` le rappelle au train suivant).
"""

from __future__ import annotations

from sqlalchemy import inspect, text

from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

#: Les tables telles que la 0385 les trouve : seulement les colonnes qu'elle lit.
AVANT = (
    "CREATE TABLE point_conseil (id SERIAL PRIMARY KEY, valide_par_id INTEGER)",
    "CREATE TABLE point_conseil_present (id SERIAL PRIMARY KEY, valide_par_id INTEGER)",
    "CREATE TABLE point_conseil_commentaire (id SERIAL PRIMARY KEY, saisi_par_id INTEGER)",
    "CREATE TABLE versement_courriel (id SERIAL PRIMARY KEY, transfere_par_id INTEGER NOT NULL)",
    "INSERT INTO point_conseil (id, valide_par_id) VALUES (1, 7), (2, NULL)",
    "INSERT INTO point_conseil_present (id, valide_par_id) VALUES (1, 7), (2, NULL)",
    "INSERT INTO point_conseil_commentaire (id, saisi_par_id) VALUES (1, 7), (2, NULL)",
    "INSERT INTO versement_courriel (id, transfere_par_id) VALUES (1, 7)",
)


def _faits(conn, table: str, fait: str) -> dict[int, bool]:
    return dict(conn.execute(text(f"SELECT id, {fait} FROM {table} ORDER BY id")).all())  # noqa: S608


def test_le_fait_est_repris_et_l_identifiant_garde():
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as conn:
        for sql in AVANT:
            conn.execute(text(sql))
    migration = charger_migration("0385")

    jouer_pas(moteur, migration.upgrade)
    jouer_pas(moteur, migration.upgrade)  # idempotente : un second passage ne change rien

    with moteur.connect() as conn:
        assert _faits(conn, "point_conseil", "valide_en_l_etat") == {1: True, 2: False}
        assert _faits(conn, "point_conseil_present", "par_derogation") == {1: True, 2: False}
        assert _faits(conn, "point_conseil_commentaire", "par_derogation") == {1: True, 2: False}
        #  Rien n'est délié par la migration : l'identifiant reste où il était.
        assert (
            conn.execute(text("SELECT valide_par_id FROM point_conseil WHERE id = 1")).scalar() == 7
        )
    colonne = next(
        c
        for c in inspect(moteur).get_columns("versement_courriel")
        if c["name"] == "transfere_par_id"
    )
    assert colonne["nullable"]

    jouer_pas(moteur, migration.downgrade)
    assert "par_derogation" not in {
        c["name"] for c in inspect(moteur).get_columns("point_conseil_present")
    }
