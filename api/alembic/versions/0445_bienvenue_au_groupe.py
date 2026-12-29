"""Le message de bienvenue d'un compte n'est envoyé au groupe qu'une fois (#4342)

Colonne neuve et nullable : la date de l'envoi, `NULL` tant qu'il n'a pas eu lieu.

Revision ID: 0445
Revises: 0444
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0445"
down_revision = "0444"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "bienvenue_groupe_le" not in colonnes_presentes(op.get_bind(), "utilisateur"):
        op.add_column(
            "utilisateur", sa.Column("bienvenue_groupe_le", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    op.drop_column("utilisateur", "bienvenue_groupe_le")
