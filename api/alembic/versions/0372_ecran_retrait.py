"""Second temps du retrait de l'écran de hall : la table `ecran` et `appairage_ecran.perimetre` partent (#3271).

L'écran de hall est coupé depuis #3183 (v3.134.0, migration 0357 : lignes archivées,
`coupe_le`). Le code a cessé d'en dépendre au premier temps : le modèle `Ecran` et le
champ `AppairageEcran.perimetre` ont quitté le code, annoncés dans `CONTRACTIONS`
(`tests/aides_contractions.py`). Cette migration, d'une version ultérieure, retire la
table et la colonne. La preuve qu'elles ne portent rien qui ne soit perdu est lue sur la
production, dans `PREUVES_SANS_PERTE`.

L'image précédente ne lit ni n'écrit ni la table ni la colonne : revenir en arrière
reste un changement d'image (#1757). Les cinq routes `/ecrans` que le contrat garde
pour les apps publiées ne les lisent pas non plus.

Une base posée après le premier temps (`create_all`) n'a ni la table ni la colonne : la
migration ne retire que ce qui existe. Les appels sont écrits en littéral : c'est ce que
`test_migrations_compatibles.py` sait lire.

Revision ID: 0372
Revises: 0371
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes, tables_presentes

revision = "0372"
down_revision = "0371"
branch_labels = None
depends_on = None


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if "ecran" in tables_presentes(op.get_bind()):
        op.drop_table("ecran")
    if "perimetre" in colonnes_presentes(op.get_bind(), "appairage_ecran"):
        op.drop_column("appairage_ecran", "perimetre")


def downgrade() -> None:
    #  La table et la colonne reviennent vides : leurs lignes ne se recréent pas, elles
    #  vivent dans les sauvegardes d'avant (`import_copropriete.TABLES_RETIREES`).
    if "ecran" not in tables_presentes(op.get_bind()):
        op.create_table(
            "ecran",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("nom", sa.String(), nullable=False),
            sa.Column("perimetre", sa.String(), nullable=False),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
            sa.Column("empreinte", sa.String(), nullable=False),
            sa.Column("expire_le", sa.DateTime(), nullable=False),
            sa.Column("vu_le", sa.DateTime(), nullable=True),
            sa.Column("coupe_le", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("empreinte", name="uq_ecran_empreinte"),
        )
    if "perimetre" not in colonnes_presentes(op.get_bind(), "appairage_ecran"):
        op.add_column("appairage_ecran", sa.Column("perimetre", sa.String(), nullable=True))
