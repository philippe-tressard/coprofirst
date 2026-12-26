"""Le code remis à l'app qui se connecte par le navigateur, et le défi qui le lie (#3905).

Un AJOUT seul (#1757) : une table neuve et une colonne facultative, que la version
précédente du code ne lit pas.

Revision ID: 0422
Revises: 0421
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes, tables_presentes

revision = "0422"
down_revision = "0421"
branch_labels = None
depends_on = None

CODE = "code_connexion_app"
DEFI = "defi_passkey"
CONDENSE = "condense_app"


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if CODE not in tables_presentes(op.get_bind()):
        op.create_table(
            CODE,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("empreinte", sa.String, nullable=False),
            sa.Column(
                "utilisateur_id", sa.Integer, sa.ForeignKey("utilisateur.id"), nullable=False
            ),
            sa.Column("condense_app", sa.String, nullable=False),
            sa.Column("empreinte_compte", sa.String, nullable=False),
            sa.Column("session_id", sa.String, nullable=False),
            sa.Column("expire_le", sa.DateTime, nullable=False),
            sa.Column("servi_le", sa.DateTime, nullable=True),
        )
        op.create_index("ix_code_connexion_app_empreinte", CODE, ["empreinte"], unique=True)
        op.create_index("ix_code_connexion_app_utilisateur_id", CODE, ["utilisateur_id"])
    if CONDENSE not in colonnes_presentes(op.get_bind(), DEFI):
        op.add_column(DEFI, sa.Column(CONDENSE, sa.String, nullable=True))


def downgrade() -> None:
    op.drop_column(DEFI, CONDENSE)
    op.drop_table(CODE)
