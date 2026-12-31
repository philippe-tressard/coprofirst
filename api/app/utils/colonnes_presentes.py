"""Les colonnes présentes d'une table, pour une migration rejouable (#2950).

Une migration teste l'existence d'une colonne avant `add_column` ou `drop_column`
— un redémarrage après une migration interrompue la rejoue (0312). La lecture
`{c["name"] for c in sa.inspect(conn).get_columns(table)}` était recopiée dans
seize migrations sur soixante et une, sous quatre noms (`_colonnes`, `_presentes`,
`_presente`, `_existe`). Les migrations à venir l'appellent ici, comme
`utils/textes_livres` pour un texte livré.

🔴 **Compatible pour toujours.** Une migration est figée : elle importera cette
fonction tant qu'elle existera. Sa signature et ce qu'elle rend ne changent
jamais ; une variante s'ajoute à côté, sous un autre nom.

🔒 `tests/test_textes_livres.py` : une migration nouvelle qui recopie ce corps, ou
celui de `textes_livres.lire_texte`, échoue.
"""

from __future__ import annotations

import sqlalchemy as sa


def colonnes_presentes(conn, table: str) -> set[str]:
    """Les noms des colonnes de `table`, lus dans la base par la connexion donnée.

    Dans une migration : `colonnes_presentes(op.get_bind(), TABLE)`.
    """
    return {c["name"] for c in sa.inspect(conn).get_columns(table)}


def tables_presentes(conn) -> set[str]:
    """Les noms des tables de la base, lus par la connexion donnée — pour une migration
    qui retire une table (`drop_table`) ou la recrée au retour, rejouable (#3271).

    Dans une migration : `tables_presentes(op.get_bind())`.
    """
    return set(sa.inspect(conn).get_table_names())


def unicites_presentes(conn, table: str) -> set[str]:
    """Les noms des contraintes d'unicité de `table` — pour une migration qui en ajoute une,
    rejouable (#4368).

    Dans une migration : `unicites_presentes(op.get_bind(), TABLE)`.
    """
    return {c["name"] for c in sa.inspect(conn).get_unique_constraints(table)}


def verifications_presentes(conn, table: str) -> set[str]:
    """Les noms des contraintes de vérification (`CHECK`) de `table` — pour une migration qui en
    ajoute une, rejouable (#4370).

    Dans une migration : `verifications_presentes(op.get_bind(), TABLE)`.
    """
    return {c["name"] for c in sa.inspect(conn).get_check_constraints(table)}


def nb_doublons(conn, table: str, colonnes: tuple[str, ...]) -> int:
    """Combien de combinaisons de `colonnes` figurent sur plusieurs lignes de `table` — ce qui
    ferait échouer la pose d'une unicité (#4368). Une valeur vide n'en double aucune autre,
    comme PostgreSQL en juge.

    Dans une migration : `nb_doublons(op.get_bind(), TABLE, ("a", "b"))`.
    """
    champs = [sa.column(c) for c in colonnes]
    doubles = (
        sa.select(*champs)
        .select_from(sa.table(table))
        .where(*(c.is_not(None) for c in champs))
        .group_by(*champs)
        .having(sa.func.count() > 1)
        .subquery()
    )
    return conn.execute(sa.select(sa.func.count()).select_from(doubles)).scalar_one()
