"""Le plan des lots : les photos des sous-sols et de leurs places (#3856)

Une table neuve, vide : l'image précédente l'ignore, revenir en arrière reste un changement
d'image (#1757).

Revision ID: 0409
Revises: 0408
"""

import sqlalchemy as sa

from alembic import op

revision = "0409"
down_revision = "0408"
branch_labels = None
depends_on = None

TABLE = "plan_photo"  # constante du fichier


def upgrade() -> None:
    if TABLE in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("etage", sa.Integer(), nullable=True, unique=True),
        sa.Column(
            "lot_id",
            sa.Integer(),
            sa.ForeignKey("lot.id", ondelete="CASCADE"),
            nullable=True,
            unique=True,
        ),
        sa.Column("photos_urls", sa.String(), nullable=False, server_default="[]"),
        sa.CheckConstraint("(etage IS NULL) <> (lot_id IS NULL)", name="ck_plan_photo_cible"),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
