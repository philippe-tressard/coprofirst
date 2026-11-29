"""La TV d'un compte (#3182) : la table `television`, et le compte qui confirme un appairage.

Un AJOUT seul (#1757) : une table neuve et une colonne nullable sur `appairage_ecran`. La
version précédente du code ne les lit pas — revenir à son image ne demande aucune
restauration. La TV ne porte que l'identifiant de son compte et le nom qu'il lui donne.

Revision ID: 0355
Revises: 0354
"""

import sqlalchemy as sa
from alembic import op

from app.utils.colonnes_presentes import colonnes_presentes

revision = "0355"
down_revision = "0354"
branch_labels = None
depends_on = None

TELEVISION = "television"  # identifiant : constante du fichier
APPAIRAGE = "appairage_ecran"  # identifiant : constante du fichier
COMPTE = "utilisateur_id"  # identifiant : constante du fichier


def upgrade() -> None:
    #  Rejouable : un redémarrage après une migration interrompue la relance (0312).
    if TELEVISION not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            TELEVISION,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(COMPTE, sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=False),
            sa.Column("nom", sa.String(), nullable=False),
            sa.Column("cree_le", sa.DateTime(), nullable=False),
            sa.Column("empreinte", sa.String(), nullable=False),
            sa.Column("expire_le", sa.DateTime(), nullable=False),
            sa.Column("vu_le", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("empreinte", name="uq_television_empreinte"),
        )
        op.create_index("ix_television_utilisateur_id", TELEVISION, [COMPTE])
    if COMPTE not in colonnes_presentes(op.get_bind(), APPAIRAGE):
        op.add_column(
            APPAIRAGE,
            sa.Column(COMPTE, sa.Integer(), sa.ForeignKey("utilisateur.id"), nullable=True),
        )


def downgrade() -> None:
    if COMPTE in colonnes_presentes(op.get_bind(), APPAIRAGE):
        op.drop_column(APPAIRAGE, COMPTE)
    op.drop_table(TELEVISION)
