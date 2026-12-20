"""Le dialogue d'un bug remonté avec son auteur, dans son dossier (#3732, lot 2b).

Un AJOUT seul (#1757) : trois colonnes nullables ou à défaut sur `remontee_bug`, et une
table neuve, `remontee_message`, que la version précédente du code ne lit pas — revenir
à son image ne demande aucune restauration. Rien de personnel : la table ne garde que
des identifiants (le commentaire GitHub, la Suite du dossier), jamais un texte.

Revision ID: 0373
Revises: 0372
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes, tables_presentes

revision = "0373"
down_revision = "0372"
branch_labels = None
depends_on = None


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    presentes = colonnes_presentes(op.get_bind(), "remontee_bug")
    if "question_posee_le" not in presentes:
        op.add_column("remontee_bug", sa.Column("question_posee_le", sa.DateTime(), nullable=True))
    if "relance_le" not in presentes:
        op.add_column("remontee_bug", sa.Column("relance_le", sa.DateTime(), nullable=True))
    if "suivi_clos" not in presentes:
        op.add_column(
            "remontee_bug",
            sa.Column("suivi_clos", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if "remontee_message" not in tables_presentes(op.get_bind()):
        op.create_table(
            "remontee_message",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "remontee_id", sa.Integer(), sa.ForeignKey("remontee_bug.id"), nullable=False
            ),
            sa.Column("sens", sa.String(), nullable=False),
            sa.Column("type", sa.String(), nullable=False),
            sa.Column("commentaire_id", sa.BigInteger(), nullable=True),
            sa.Column("evolution_id", sa.Integer(), nullable=True),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
        )
        op.create_index("ix_remontee_message_remontee_id", "remontee_message", ["remontee_id"])
        op.create_index(
            "ix_remontee_message_commentaire_id",
            "remontee_message",
            ["commentaire_id"],
            unique=True,
        )
        op.create_index(
            "ix_remontee_message_evolution_id", "remontee_message", ["evolution_id"], unique=True
        )


def downgrade() -> None:
    if "remontee_message" in tables_presentes(op.get_bind()):
        op.drop_table("remontee_message")
    for colonne in ("question_posee_le", "relance_le", "suivi_clos"):
        if colonne in colonnes_presentes(op.get_bind(), "remontee_bug"):
            op.drop_column("remontee_bug", colonne)
