"""La remontée d'un bug garde la description de ses images (#3735).

Les images d'un dossier Bug sont décrites par l'assistant IA du site avant la remontée
(`utils/remontees_bug/captures`) — une seule fois : `remontee_bug.pieces_decrites` garde
la description, et un nouvel essai d'envoi ne la refacture pas. Colonne nullable : la
version précédente du code l'ignore (#1757).

Revision ID: 0390
Revises: 0389
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0390"
down_revision = "0389"
branch_labels = None
depends_on = None

TABLE = "remontee_bug"


def upgrade() -> None:
    if "pieces_decrites" not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column("pieces_decrites", sa.Text(), nullable=True))


def downgrade() -> None:
    if "pieces_decrites" in colonnes_presentes(op.get_bind(), TABLE):
        op.drop_column(TABLE, "pieces_decrites")
