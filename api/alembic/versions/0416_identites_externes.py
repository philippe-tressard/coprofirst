"""Les identités Google et Apple liées à un compte, et leurs tentatives (#3775).

Un AJOUT seul (#1757) : deux tables neuves, que la version précédente du code ne lit pas.
Aucun compte existant n'est touché : un lien ne naît que d'un geste de la personne.

Revision ID: 0416
Revises: 0415
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import tables_presentes

revision = "0416"
down_revision = "0415"
branch_labels = None
depends_on = None

IDENTITE = "identite_externe"
TENTATIVE = "tentative_externe"


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    tables = tables_presentes(op.get_bind())
    if IDENTITE not in tables:
        op.create_table(
            IDENTITE,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column(
                "utilisateur_id", sa.Integer, sa.ForeignKey("utilisateur.id"), nullable=False
            ),
            sa.Column("fournisseur", sa.String, nullable=False),
            sa.Column("sujet", sa.String, nullable=False),
            sa.Column("cree_le", sa.DateTime, nullable=False),
            sa.Column("utilisee_le", sa.DateTime, nullable=True),
            sa.UniqueConstraint("fournisseur", "sujet", name="uq_identite_externe_sujet"),
            sa.UniqueConstraint("utilisateur_id", "fournisseur", name="uq_identite_externe_compte"),
        )
        op.create_index("ix_identite_externe_utilisateur_id", IDENTITE, ["utilisateur_id"])
    if TENTATIVE not in tables:
        op.create_table(
            TENTATIVE,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("demande", sa.String, nullable=False),
            sa.Column("usage", sa.String, nullable=False),
            sa.Column("fournisseur", sa.String, nullable=False),
            sa.Column("navigateur", sa.String, nullable=False),
            sa.Column("verificateur", sa.String, nullable=False, server_default=""),
            sa.Column("nonce", sa.String, nullable=False, server_default=""),
            sa.Column("sujet", sa.String, nullable=True),
            #  Sans clé étrangère : une tentative vit quelques minutes (`models/identites`).
            sa.Column("utilisateur_id", sa.Integer, nullable=True),
            sa.Column("expire_le", sa.DateTime, nullable=False),
        )
        op.create_index("ix_tentative_externe_demande", TENTATIVE, ["demande"], unique=True)


def downgrade() -> None:
    op.drop_table(TENTATIVE)
    op.drop_table(IDENTITE)
