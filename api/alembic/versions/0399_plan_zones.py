"""Le plan des lots : les niveaux, leurs zones, et les lots de chaque zone (#3931)

Deuxième étape du plan à l'échelle (spec `plan-des-lots.md`, D29) : la disposition intérieure,
que l'éditeur dessine. Trois tables neuves, vides : l'image précédente les ignore, revenir en
arrière reste un changement d'image (#1757).

Revision ID: 0399
Revises: 0398
"""

import sqlalchemy as sa

from alembic import op

revision = "0399"
down_revision = "0398"
branch_labels = None
depends_on = None

NIVEAU, ZONE, LIEN = "plan_niveau", "plan_zone", "plan_zone_lot"  # constantes du fichier


def _cle(nom: str, cible: str, suppression: str, **options) -> sa.Column:
    return sa.Column(nom, sa.Integer(), sa.ForeignKey(cible, ondelete=suppression), **options)


def upgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()
    if NIVEAU not in tables:
        op.create_table(
            NIVEAU,
            sa.Column("id", sa.Integer(), primary_key=True),
            _cle("batiment_id", "batiment.id", "CASCADE", nullable=True),
            sa.Column("etage", sa.Integer(), nullable=False),
            sa.Column("origine_x", sa.Float(), nullable=False, server_default="0"),
            sa.Column("origine_y", sa.Float(), nullable=False, server_default="0"),
            sa.Column("angle", sa.Float(), nullable=False, server_default="0"),
            sa.Column("contours", sa.String(), nullable=False, server_default="[]"),
            sa.Column("orientations", sa.String(), nullable=False, server_default="{}"),
            sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
            sa.UniqueConstraint(
                "batiment_id", "etage", name="uq_plan_niveau", postgresql_nulls_not_distinct=True
            ),
        )
        op.create_index("ix_plan_niveau_batiment_id", NIVEAU, ["batiment_id"])
    if ZONE not in tables:
        op.create_table(
            ZONE,
            sa.Column("id", sa.Integer(), primary_key=True),
            _cle("niveau_id", "plan_niveau.id", "CASCADE", nullable=False),
            sa.Column("nature", sa.String(), nullable=False),
            sa.Column("contour", sa.String(), nullable=False, server_default="[]"),
            sa.Column("portes", sa.String(), nullable=False, server_default="[]"),
            sa.Column("colonne", sa.Integer(), nullable=True),
            _cle("circulation_perimetre_id", "perimetre.id", "SET NULL", nullable=True),
        )
        for colonne in ("niveau_id", "colonne", "circulation_perimetre_id"):
            op.create_index(f"ix_plan_zone_{colonne}", ZONE, [colonne])
    if LIEN not in tables:
        op.create_table(
            LIEN,
            _cle("zone_id", "plan_zone.id", "CASCADE", primary_key=True),
            _cle("lot_id", "lot.id", "CASCADE", primary_key=True),
        )
        op.create_index("ix_plan_zone_lot_lot_id", LIEN, ["lot_id"])


def downgrade() -> None:
    op.drop_table(LIEN)
    op.drop_table(ZONE)
    op.drop_table(NIVEAU)
