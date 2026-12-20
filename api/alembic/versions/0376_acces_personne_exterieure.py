"""La personne extérieure qui a en main un badge du lot (#3777, 20/12/2026).

L'infirmier, le proche, l'artisan venu chez un résident : ni compte ni fiche du carnet.
Sa fiche (`personne_exterieure`) porte sa fonction, son nom et, s'ils sont donnés, un
téléphone et un courriel ; le badge la désigne (`personne_exterieure_id`). La clé
étrangère est `ON DELETE SET NULL` : la fiche s'efface avec la remise, et le badge se
délie de lui-même.

Un AJOUT seul (#1757) : une table neuve, une colonne nullable, sa clé et son index —
l'image précédente les ignore.

Revision ID: 0376
Revises: 0375
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0376"
down_revision = "0375"
branch_labels = None
depends_on = None

TABLE_PERSONNE = "personne_exterieure"  # identifiant : constante du fichier
TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
COLONNE = "personne_exterieure_id"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if not sa.inspect(op.get_bind()).has_table(TABLE_PERSONNE):
        op.create_table(
            TABLE_PERSONNE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("fonction", sa.String(length=80), nullable=False),
            sa.Column("nom", sa.String(length=120), nullable=False),
            sa.Column("telephone", sa.String(length=30), nullable=True),
            sa.Column("courriel", sa.String(length=254), nullable=True),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
        )
    for table in TABLES:
        if COLONNE not in colonnes_presentes(op.get_bind(), table):
            op.add_column(
                table,
                sa.Column(
                    COLONNE,
                    sa.Integer(),
                    sa.ForeignKey(f"{TABLE_PERSONNE}.id", ondelete="SET NULL"),
                    nullable=True,
                ),
            )
            op.create_index(f"ix_{table}_{COLONNE}", table, [COLONNE])


def downgrade() -> None:
    for table in TABLES:
        if COLONNE in colonnes_presentes(op.get_bind(), table):
            op.drop_index(f"ix_{table}_{COLONNE}", table_name=table)
            op.drop_column(table, COLONNE)
    if sa.inspect(op.get_bind()).has_table(TABLE_PERSONNE):
        op.drop_table(TABLE_PERSONNE)
