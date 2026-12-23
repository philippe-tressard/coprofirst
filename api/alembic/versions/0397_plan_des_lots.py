"""Le plan des lots : le repère de la résidence et le contour de ses bâtiments (#3930)

Première étape du plan à l'échelle (spec `plan-des-lots.md`, D29). Deux tables neuves,
vides : l'image précédente les ignore, revenir en arrière reste un changement d'image
(#1757). Les niveaux et les zones viendront avec l'éditeur (#3931).

Revision ID: 0397
Revises: 0396
"""

import sqlalchemy as sa

from alembic import op

revision = "0397"
down_revision = "0396"
branch_labels = None
depends_on = None

REPERE, BATIMENT = "plan_repere", "plan_batiment"  # identifiants : constantes du fichier


def upgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()
    if REPERE not in tables:
        op.create_table(
            REPERE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("longitude", sa.Float(), nullable=False),
            sa.Column("latitude", sa.Float(), nullable=False),
            sa.Column("angle", sa.Float(), nullable=False, server_default="0"),
            sa.Column("adresse_lue", sa.String(), nullable=False, server_default=""),
            sa.Column("parcelles", sa.String(), nullable=False, server_default="[]"),
            sa.Column("lu_le", sa.DateTime(), nullable=False),
        )
    if BATIMENT not in tables:
        op.create_table(
            BATIMENT,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "batiment_id",
                sa.Integer(),
                sa.ForeignKey("batiment.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("reference", sa.String(), nullable=False, server_default=""),
            sa.Column("contour", sa.String(), nullable=False, server_default="[]"),
        )
        op.create_index("ix_plan_batiment_batiment_id", BATIMENT, ["batiment_id"])


def downgrade() -> None:
    op.drop_index("ix_plan_batiment_batiment_id", table_name=BATIMENT)
    op.drop_table(BATIMENT)
    op.drop_table(REPERE)
