"""L'arrivée ou l'achat déclaré à l'inscription : `arrivee_declaree` et `arrivee_bien` (#4130)

Tables neuves : l'image précédente les ignore, revenir en arrière reste un changement
d'image (#1757).

Revision ID: 0426
Revises: 0425
"""

import sqlalchemy as sa

from alembic import op

revision = "0426"
down_revision = "0425"
branch_labels = None
depends_on = None


def upgrade() -> None:
    presentes = sa.inspect(op.get_bind()).get_table_names()
    if "arrivee_declaree" not in presentes:
        op.create_table(
            "arrivee_declaree",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "utilisateur_id",
                sa.Integer(),
                sa.ForeignKey("utilisateur.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("donnee_le", sa.DateTime(), nullable=False),
            sa.Column("emmenage", sa.Boolean(), nullable=True),
            sa.Column("achat", sa.Boolean(), nullable=True),
            sa.Column("date_arrivee", sa.Date(), nullable=True),
            sa.Column("ancien_coproprietaire", sa.String(length=120), nullable=True),
            sa.Column("achat_a_plusieurs", sa.Boolean(), nullable=True),
            sa.Column("nom_interphone", sa.String(length=120), nullable=True),
            sa.Column("traitee_le", sa.DateTime(), nullable=True),
        )
        op.create_index(
            "ix_arrivee_declaree_utilisateur_id",
            "arrivee_declaree",
            ["utilisateur_id"],
            unique=True,
        )
    if "arrivee_bien" not in presentes:
        op.create_table(
            "arrivee_bien",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "arrivee_id",
                sa.Integer(),
                sa.ForeignKey("arrivee_declaree.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("nature", sa.String(length=20), nullable=False),
            sa.Column("numero", sa.String(length=20), nullable=True),
            sa.Column("traite_le", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_arrivee_bien_arrivee_id", "arrivee_bien", ["arrivee_id"])


def downgrade() -> None:
    op.drop_table("arrivee_bien")
    op.drop_table("arrivee_declaree")
