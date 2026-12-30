"""Une demande de badge peut être à une personne sans compte (#4370)

Le compte devient facultatif, et une colonne neuve garde le nom de qui n'en a pas. L'image
précédente lit les demandes d'un compte comme avant (#1757) ; elle ne sait pas ouvrir une demande
sans compte, qui attend le retour de celle-ci.

Revision ID: 0457
Revises: 0456
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0457"
down_revision = "0456"
branch_labels = None
depends_on = None

TABLE, NOM = "commande_acces", "demandeur_nom"


def upgrade() -> None:
    if NOM not in colonnes_presentes(op.get_bind(), TABLE):
        op.add_column(TABLE, sa.Column(NOM, sa.String(), nullable=True))
    op.alter_column(TABLE, "user_id", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    #  Sans compte, une demande n'a pas de place dans l'ancienne table.
    table = sa.table(TABLE, sa.column("user_id", sa.Integer()))
    op.execute(table.delete().where(table.c.user_id.is_(None)))
    op.alter_column(TABLE, "user_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column(TABLE, NOM)
