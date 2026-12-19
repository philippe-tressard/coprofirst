"""La file d'envoi des bugs remontés à l'éditeur (spec `remontee-bugs.md`, lot 2a).

Un AJOUT seul (#1757) : une table neuve, que la version précédente du code ne lit pas —
revenir à son image ne demande aucune restauration. La table ne porte rien de personnel :
l'affaire se relit à l'envoi.

Revision ID: 0369
Revises: 0368
"""

import sqlalchemy as sa
from alembic import op

revision = "0369"
down_revision = "0368"
branch_labels = None
depends_on = None

TABLE = "remontee_bug"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if TABLE not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            TABLE,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("ticket.id"), nullable=False),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
            sa.Column("statut", sa.String(), nullable=False, server_default="en_attente"),
            sa.Column("tentatives", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("prochain_essai_le", sa.DateTime(), nullable=False),
            sa.Column("motif", sa.String(), nullable=True),
            sa.Column("numero_ticket", sa.Integer(), nullable=True),
            sa.Column("envoye_le", sa.DateTime(), nullable=True),
            sa.Column("agent", sa.String(), nullable=True),
        )
        op.create_index("ix_remontee_bug_ticket_id", TABLE, ["ticket_id"], unique=True)
        op.create_index("ix_remontee_bug_statut", TABLE, ["statut"])


def downgrade() -> None:
    op.drop_table(TABLE)
