"""Un consommable parmi le matériel : « nature » s'élargit à vingt caractères (#4415)

« consommable » en a onze, la colonne en tenait dix. Aucune ligne n'est touchée, et PostgreSQL
ne réécrit pas la table pour un texte plus long.

⚠️ L'image précédente lit « nature » dans une liste fermée : revenue en service (#1757), elle ne
rendrait plus Espace CS › Matériel & clés tant qu'une fiche de consommable existe. Aucun autre
écran ne lit cette table.

Revision ID: 0459
Revises: 0458
"""

import sqlalchemy as sa

from alembic import op

revision = "0459"
down_revision = "0458"
branch_labels = None
depends_on = None

TABLE = "objet_commun"  # constante du fichier


def upgrade() -> None:
    op.alter_column(
        TABLE,
        "nature",
        existing_type=sa.String(length=10),
        type_=sa.String(length=20),
        existing_nullable=False,
    )


def downgrade() -> None:
    """Refusé par la base tant qu'une fiche de consommable existe : elle ne se devine pas clé."""
    op.alter_column(
        TABLE,
        "nature",
        existing_type=sa.String(length=20),
        type_=sa.String(length=10),
        existing_nullable=False,
    )
