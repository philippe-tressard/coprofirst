"""La migration 0386 rattrape les durées de #3803 sur les lignes d'avant.

Test de transition : il se retire après la MEP qui applique la 0386
(`test_migrations_livrees_sans_test.py` le rappelle au train suivant).
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import text

from app.utils import horloge
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

TABLES = (
    "CREATE TABLE relance_courriel (id INTEGER PRIMARY KEY, cree_le TIMESTAMP)",
    "CREATE TABLE reponse_relance (id INTEGER PRIMARY KEY, relance_id INTEGER)",
    "CREATE TABLE versement_courriel (id INTEGER PRIMARY KEY, cree_le TIMESTAMP, "
    "valide_le TIMESTAMP, premier_nom VARCHAR, premier_adresse VARCHAR)",
    "CREATE TABLE delegation (id INTEGER PRIMARY KEY, statut VARCHAR, motif VARCHAR, "
    "revoque_le TIMESTAMP, date_fin DATE)",
    "CREATE TABLE vigik_import (id INTEGER PRIMARY KEY, importe_le TIMESTAMP, "
    "nom_proprietaire VARCHAR NOT NULL, nom_locataire VARCHAR)",
    "CREATE TABLE telecommande_import (id INTEGER PRIMARY KEY, importe_le TIMESTAMP, "
    "nom_proprietaire VARCHAR NOT NULL, nom_locataire VARCHAR)",
    "CREATE TABLE lot_import (id INTEGER PRIMARY KEY, importe_le TIMESTAMP, "
    "nom_coproprietaire VARCHAR)",
    "CREATE TABLE point_conseil (id INTEGER PRIMARY KEY, etat VARCHAR, pdf_cle VARCHAR)",
    "CREATE TABLE point_conseil_present (id INTEGER PRIMARY KEY, point_id INTEGER, "
    "telephone VARCHAR, email VARCHAR)",
)


def test_les_trois_regles_sont_rattrapees_une_fois():
    moteur = moteur_de_test(schema=False)
    m, j = horloge.maintenant(), horloge.aujourd_hui()
    d = timedelta
    with moteur.begin() as c:
        for sql in TABLES:
            c.execute(text(sql))
        c.execute(
            text("INSERT INTO relance_courriel VALUES (1, :vieille), (2, :recente)"),
            {"vieille": m - d(days=3 * 365 + 1), "recente": m - d(days=10)},
        )
        c.execute(text("INSERT INTO reponse_relance VALUES (1, 1), (2, 2)"))
        c.execute(
            text(
                "INSERT INTO versement_courriel VALUES "
                "(1, :vieux, NULL, 'N', 'a@example.com'), (2, :recent, NULL, 'N', 'a@example.com'), "
                "(3, :recent, :recent, 'N', 'a@example.com')"
            ),
            {"vieux": m - d(days=91), "recent": m - d(days=10)},
        )
        c.execute(
            text(
                "INSERT INTO delegation VALUES "
                "(1, 'revoquee', 'Motif', :il_y_a_2_ans, NULL), "
                "(2, 'revoquee', 'Motif', :il_y_a_1_mois, NULL), "
                "(3, 'active', 'Motif', NULL, :hier), "
                "(4, 'active', 'Motif', NULL, NULL)"
            ),
            {
                "il_y_a_2_ans": m - d(days=730),
                "il_y_a_1_mois": m - d(days=30),
                "hier": j - d(days=1),
            },
        )

        for table in ("vigik_import", "telecommande_import"):
            c.execute(
                text(f"INSERT INTO {table} VALUES (1, :vieux, 'N', 'L'), (2, :recent, 'N', 'L')"),
                {"vieux": m - d(days=2 * 365 + 1), "recent": m - d(days=10)},
            )
        c.execute(
            text("INSERT INTO lot_import VALUES (1, :vieux, 'N'), (2, :recent, 'N')"),
            {"vieux": m - d(days=2 * 365 + 1), "recent": m - d(days=10)},
        )
        c.execute(
            text(
                "INSERT INTO point_conseil VALUES (1, 'valide', NULL), (2, 'en_cours', NULL), "
                "(3, 'valide', 'prive/points-conseil/p.pdf')"
            )
        )
        c.execute(
            text(
                "INSERT INTO point_conseil_present VALUES (1, 1, '01', 'a@example.com'), "
                "(2, 2, '02', 'b@example.com'), (3, 3, '03', 'c@example.com')"
            )
        )

    migration = charger_migration("0386")
    jouer_pas(moteur, migration.upgrade)
    jouer_pas(moteur, migration.upgrade)  # idempotente

    with moteur.connect() as c:
        assert [r for (r,) in c.execute(text("SELECT id FROM relance_courriel"))] == [2]
        assert [r for (r,) in c.execute(text("SELECT relance_id FROM reponse_relance"))] == [2]
        noms = dict(c.execute(text("SELECT id, premier_nom FROM versement_courriel")).all())
        assert noms == {1: None, 2: "N", 3: None}
        motifs = dict(c.execute(text("SELECT id, motif FROM delegation")).all())
        assert motifs == {2: "", 3: "", 4: "Motif"}
        for table in ("vigik_import", "telecommande_import"):
            noms = c.execute(text(f"SELECT id, nom_proprietaire, nom_locataire FROM {table}"))
            assert sorted(noms) == [(1, "", None), (2, "N", "L")]
        lots = dict(c.execute(text("SELECT id, nom_coproprietaire FROM lot_import")).all())
        assert lots == {1: None, 2: "N"}
        contacts = dict(c.execute(text("SELECT id, email FROM point_conseil_present")).all())
        assert contacts == {1: None, 2: "b@example.com", 3: "c@example.com"}
