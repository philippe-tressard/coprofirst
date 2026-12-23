"""Un lot garde la désignation du règlement, et reçoit un nom courant (#3959)

Deux colonnes facultatives, vides : l'image précédente les ignore, revenir en arrière reste
un changement d'image (#1757). Aucune reprise : la trace des imports passés porte les codes
du classeur (« PS », « CA »), pas les mots de l'acte.

Revision ID: 0404
Revises: 0403
"""

import sqlalchemy as sa

from alembic import op
from app.utils.colonnes_presentes import colonnes_presentes

revision = "0404"
down_revision = "0403"
branch_labels = None
depends_on = None

TABLE = "lot"
COLONNES = ("designation_reglement", "nom_courant")


def upgrade() -> None:
    presentes = colonnes_presentes(op.get_bind(), TABLE)
    for colonne in COLONNES:
        if colonne not in presentes:
            op.add_column(TABLE, sa.Column(colonne, sa.String(), nullable=True))


def downgrade() -> None:
    for colonne in reversed(COLONNES):
        op.drop_column(TABLE, colonne)
