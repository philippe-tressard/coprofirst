"""Qui a modifié en dernier un badge ou une télécommande (demande du 18/12/2026).

La date de la dernière modification (0365) se lit dans « Badges & TC » ; le conseil
veut aussi savoir QUI l'a faite, en infobulle sur la date. `NULL` = inconnu : les
modifications d'avant cette colonne ne se reconstituent pas, et la suppression d'un
compte délie la référence (`suppression_compte`).

Un AJOUT seul (#1757) : une colonne nullable et son index, que l'image précédente ignore.

Revision ID: 0368
Revises: 0367
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0368"
down_revision = "0367"
branch_labels = None
depends_on = None

TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
COLONNE = "modifie_par_id"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    for table in TABLES:
        if COLONNE not in colonnes_presentes(op.get_bind(), table):
            op.add_column(
                table,
                sa.Column(COLONNE, sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=True),
            )
            op.create_index(f"ix_{table}_{COLONNE}", table, [COLONNE])


def downgrade() -> None:
    for table in TABLES:
        if COLONNE in colonnes_presentes(op.get_bind(), table):
            op.drop_index(f"ix_{table}_{COLONNE}", table_name=table)
            op.drop_column(table, COLONNE)
