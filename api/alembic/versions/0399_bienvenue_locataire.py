"""Le message de bienvenue d'un locataire a été publié, et quand (#3935)

Le conseil l'envoie une fois par personne : la date se pose sur ses baux en cours, et le
serveur refuse le second envoi. Colonne nullable : l'image précédente l'ignore, revenir en
arrière reste un changement d'image (#1757).

Revision ID: 0399
Revises: 0398
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0399"
down_revision = "0398"
branch_labels = None
depends_on = None

TABLE, COLONNE = "location_bail", "bienvenue_le"  # identifiants : constantes du fichier


def upgrade() -> None:
    if COLONNE in colonnes_presentes(op.get_bind(), TABLE):
        return
    op.add_column(TABLE, sa.Column(COLONNE, sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column(TABLE, COLONNE)
