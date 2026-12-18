"""Le prestataire qui détient un badge ou une télécommande (18/12/2026).

Le ménage, l'ascensoriste ont des badges : ils n'ont ni lot ni compte. L'objet désigne
alors la fiche du prestataire (`prestataire_id`), au carnet d'entretien. Les objets
existants n'en désignent aucun.

Un AJOUT seul (#1757) : une colonne nullable, sa clé étrangère et son index — l'image
précédente l'ignore.

Revision ID: 0367
Revises: 0366
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0367"
down_revision = "0366"
branch_labels = None
depends_on = None

TABLES = ("vigik", "telecommande")  # identifiants : constantes du fichier
COLONNE = "prestataire_id"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    for table in TABLES:
        if COLONNE not in colonnes_presentes(op.get_bind(), table):
            op.add_column(
                table,
                sa.Column(COLONNE, sa.Integer(), sa.ForeignKey("prestataire.id"), nullable=True),
            )
            op.create_index(f"ix_{table}_{COLONNE}", table, [COLONNE])


def downgrade() -> None:
    for table in TABLES:
        if COLONNE in colonnes_presentes(op.get_bind(), table):
            op.drop_index(f"ix_{table}_{COLONNE}", table_name=table)
            op.drop_column(table, COLONNE)
