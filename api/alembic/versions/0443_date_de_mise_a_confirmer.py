"""Le jour où un dossier est passé « à confirmer » (#4298)

Colonne neuve et nullable : la date de fin proposée à la clôture qui en sort. La
correction au crayon n'écrit aucune transition au fil, qui ne peut donc pas la dire.

Revision ID: 0443
Revises: 0442
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0443"
down_revision = "0442"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "a_confirmer_le" not in colonnes_presentes(op.get_bind(), "ticket"):
        op.add_column("ticket", sa.Column("a_confirmer_le", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("ticket", "a_confirmer_le")
