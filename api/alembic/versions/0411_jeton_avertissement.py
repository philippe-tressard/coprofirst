"""Le jeton de lecture d'un téléphone, pour la bannière d'une alerte ⚡ (#4053)

Une table neuve, vide : l'image précédente l'ignore, revenir en arrière reste un changement
d'image (#1757). La ligne part avec son appareil, en base.

Revision ID: 0411
Revises: 0410
"""

import sqlalchemy as sa

from alembic import op

revision = "0411"
down_revision = "0410"
branch_labels = None
depends_on = None

TABLE = "jeton_avertissement"  # constante du fichier


def upgrade() -> None:
    if TABLE in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "appareil_id",
            sa.Integer(),
            sa.ForeignKey("appareil.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("empreinte", sa.String(), nullable=False, unique=True),
        sa.Column("empreinte_compte", sa.String(), nullable=False),
        sa.Column("cree_le", sa.DateTime(), nullable=False),
        sa.Column("expire_le", sa.DateTime(), nullable=False),
        sa.Column("vu_le", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
