"""La fermeture du compte après un départ : `depart_compte` (#4132)

Table neuve : l'image précédente l'ignore, revenir en arrière reste un changement
d'image (#1757).

Revision ID: 0430
Revises: 0429
"""

import sqlalchemy as sa

from alembic import op

revision = "0430"
down_revision = "0429"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "depart_compte" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "depart_compte",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "utilisateur_id",
            sa.Integer(),
            sa.ForeignKey("utilisateur.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("depart_le", sa.Date(), nullable=False),
        sa.Column("prevenu_le", sa.DateTime(), nullable=True),
        sa.Column("echec_envoi_le", sa.DateTime(), nullable=True),
        sa.Column("garde_le", sa.DateTime(), nullable=True),
        sa.Column("ferme_le", sa.DateTime(), nullable=True),
        sa.Column("motif", sa.String(length=500), nullable=True),
        sa.Column(
            "decide_par_id",
            sa.Integer(),
            sa.ForeignKey("utilisateur.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_depart_compte_utilisateur_id", "depart_compte", ["utilisateur_id"], unique=True
    )
    op.create_index("ix_depart_compte_decide_par_id", "depart_compte", ["decide_par_id"])


def downgrade() -> None:
    op.drop_table("depart_compte")
